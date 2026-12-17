# Managing Runner Credentials, Versions, and Lifecycle

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams use workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, and Bitbucket Pipelines to govern code changes. When builds need internal network access, specialized hardware, or specific environment requirements, teams can configure a **self-hosted runner**: software that receives and executes Bitbucket Pipelines steps on infrastructure managed by the organization.

Installing a new runner is only the first step. A runner must also be administered throughout its lifecycle: **protecting credentials**, **updating versions**, **monitoring health**, **coordinating maintenance**, **replacing compromised secrets**, and **decommissioning completely when retired**. An outdated or misconfigured runner can stall pipelines, exhaust resources, or open unintended access paths into company infrastructure.

After completing this lesson, you will be able to:

1. Distinguish **runner registration/OAuth credentials**, **admin API tokens**, **Pipelines secured variables**, and **external credentials** used by builds.
2. Identify owner, repository/workspace scope, UUID, runner type, labels, host, and operational state.
3. Understand the secure runner registration flow, store credentials properly, and recover when credentials are lost or suspected exposed.
4. Interpret **Unregistered, Online, Offline, Disabled** states; distinguish stopping a process from disabling/deleting a runner.
5. Verify runner versions, runtime prerequisites, and update Linux Docker, Linux Shell, Windows/macOS systematically.
6. Design workflows for **maintenance, rolling replacement, incident recovery, credential replacement, and decommissioning**.
7. Read runner metadata via the Bitbucket Cloud REST API with least-privilege read permissions.
8. Run a safe test run and build pre/post-change checklists without printing secrets or running destructive commands on live machines.

> **Scope:** This lesson covers **Bitbucket Cloud Pipelines** and self-hosted runners. Bitbucket Data Center uses a different management model. Workspace, repository, runner, host, and label names are illustrative. Shell commands are examples for test machines; any stop/delete/credential-change operation on runners serving production must be approved by the owner and executed within a maintenance window. Atlassian guidelines and plan capabilities may evolve over time.

## 1. Where Does a Runner Fit in the Pipelines System?

### 1.1. Execution Flow

A step in `bitbucket-pipelines.yml` can run on cloud infrastructure managed by Atlassian or on an **organization runner**. When YAML specifies `runs-on`, Bitbucket locates an Online runner holding matching labels and dispatches the job to it.

~~~mermaid
flowchart LR
    A["Developer push / PR"] --> B["Bitbucket Cloud"]
    B --> C["Pipelines scheduler"]
    C --> D{"runs-on labels"}
    D -->|"Default cloud"| E["Atlassian-hosted build"]
    D -->|"self.hosted + labels"| F["Self-hosted runner"]
    F --> G["Organization Host / VM / Docker"]
    G --> H["Build, test, artifacts, and logs"]
    H --> I["Step / pipeline status"]
    E --> I
    I --> J["PR, reviewers, merge checks"]
~~~

A runner **is not a repository**, **is not a webhook**, and **is not a PR approval tool**. It executes commands under the permissions and environment configured for the step. Runner admin rights do not automatically make a user a repository reviewer or maintainer.

### 1.2. Repository and Workspace Runners

| Runner scope | Who can use it per configuration | When to choose |
| --- | --- | --- |
| **Repository runner** | Steps of the attached repository, with matching labels | Small teams or workloads needing permission isolation |
| **Workspace runner** | Steps from multiple repositories in the workspace can dispatch to the runner | Shared build infrastructure, centralized governance |
| **Atlassian-hosted step** | Uses default infrastructure when no private runner is specified | Builds requiring no organization-specific resources |

**Security:** Workspace runners have a broader usage scope; code from multiple repositories can be dispatched onto the same infrastructure. For projects with differing trust levels, segregate runners by repository/team/network boundary and review merge/YAML permissions rather than consolidating everything onto one host.

### 1.3. Different Runner Types

| Type | Where build commands run | Administrative notes |
| --- | --- | --- |
| **Linux Docker** | Organization-managed Docker containers | Monitor runner image, Docker daemon, disk, mounts, and container runtime |
| **Linux Shell** | Shell on a Linux machine | Commands run on host; system changes can affect subsequent jobs |
| **Windows** | PowerShell on a Windows host | Monitor Windows service/process, PowerShell, Git, Java, and file permissions |
| **macOS** | Shell on a macOS machine | Monitor Java/Git, user permissions, build tools, and host state |

**Key boundary:** Shell runners do not provide a clean container environment per step. Software installations, filesystem mutations, or OS config edits made by one job can impact other jobs. On Linux Docker, overly broad Docker socket and host mounts also raise host-access risks; containers do not equal absolute security.

## 2. Minimum Administrative Inventory per Runner

Every runner needs a secret-free operational record. Example:

| Field | Example value | Why needed |
| --- | --- | --- |
| Runner name | `runner-orders-ci-01` | Human-readable identification in UI |
| Runner UUID | `{RUNNER_UUID}` | Stable identifier when reading logs/API |
| Scope | Repository `team-platform/orders-api` | Defines which repositories are permitted to use it |
| Type | Linux Docker x86_64 | Determines image, runtime prerequisites, and maintenance commands |
| Labels | `self.hosted`, `linux`, `team.orders` | Routes steps via `runs-on` |
| Host/VM | `ci-runner-01.internal` | Identifies physical/virtual host for maintenance |
| Owner | Platform/DevOps team | Who approves changes |
| Current version | Recorded from Build Setup/logs | Compare against changelog and update policy |
| State | Online/Offline/Disabled/Unregistered | Health tracking |
| Last successful job | Run link and timestamp | Evidence the runner works |
| Credential owner | Secret manager and custodian | Establishes accountability—**never record raw values** |
| Maintenance window | Team schedule | Prevents stopping running steps |
| Recovery plan | Replacement or re-registration | Minimizes downtime |

Never put `OAUTH_CLIENT_SECRET`, API tokens, registry passwords, private keys, or full registration commands into inventory tables. Inventory docs must only hold **secret references** (record name or secret manager path), never real secrets.

### 2.1. Checking Status in the UI

With appropriate admin rights:

- **Repository runner:** open repository → **Repository settings → Pipelines → Runners**.
- **Workspace runner:** go to **Workspace settings → Pipelines → Workspace runners**.

Read name, labels, type, state, and version/update notices if shown by the UI. Button locations can shift; always verify whether you are viewing a **repository runner** or **workspace runner** before editing or deleting.

## 3. Distinguishing Credential Groups

The single most important topic in this lesson is **never treating every value called a “token” as the same thing**.

| Credential | Purpose | Where it appears | How to handle |
| --- | --- | --- | --- |
| **Runner registration/OAuth credentials** | Authenticates runner host to Bitbucket to receive jobs | Runner startup command; runner-related parameters/env vars | Store in secrets vault, limit to host/admins; replace runner identity if suspected leaked |
| **Admin Atlassian API token / OAuth access token** | Manages or reads runners via REST API, per scope | HTTP Authorization in admin tooling | Minimal scope, reasonable expiry, rotate/revoke independently |
| **Repository/workspace access token** | Git/API access within granted scope | Automation jobs or integrations | Never use in place of runner registration credentials |
| **Pipelines secured variables** | Passes app/registry/cloud credentials into a build step | Workspace, repository, or deployment variables | Never hardcode in YAML; protect scope and view rights |
| **SSH keys / registry credentials** | Clones dependencies, pulls Docker images, deploys | Secret manager, secured variables, or job identity | Isolate per environment and rotate via issuing system |
| **Short-lived OIDC token** | Exchanges job identity with cloud providers (when configured) | Pipeline steps with OIDC enabled | Prefer over long-lived static keys where supported |

**A runner OAuth secret is not a Bitbucket API token that developers generate for REST calls.** Rotating a repository API token **does not rotate** OAuth credentials bound to an existing runner. Conversely, registering a new runner does not automatically update registry passwords or cloud credentials used inside builds.

### 3.1. Credentials During Runner Registration

When choosing **Add runner**, Bitbucket guides you through name, type, and labels, then provides a **pre-configured startup command**:

- For Linux Docker: a Docker command containing runner identity and credentials.
- For Linux Shell, Windows, macOS: package download instructions and startup command with tokens/credentials.
- The startup command contains secrets and **appears only once in the UI**.
- Commands/credentials generated for **one runner** must not be used to run multiple parallel runners.

Upon runner creation, the UI attaches system labels such as `self.hosted` and architecture/OS labels (`linux`, `linux.arm64`, `linux.shell`, `windows`, `macos`). Custom labels can narrow build routing.

Never copy secret-bearing commands verbatim into READMEs, PRs, wikis, chats, issues, or public tickets. Never share screenshots exposing credential parameters. When recovery backup is required, store an encrypted copy in an organization-controlled secret manager with operator RBAC and audit trails.

### 3.2. Secure Credential Provisioning Workflow

1. Determine whether the runner belongs to a **repository** or **workspace**, its owner, and trust boundary.
2. Create the runner in the UI using an authorized admin account.
3. Assign non-sensitive names/labels; stay within UI label limits.
4. Capture the startup command **once** inside a secure session.
5. Transfer secrets into the secret manager per organizational policy; never commit them to Git.
6. Prepare the host: OS patches, firewall, runtime, service user permissions, and volumes.
7. Run the startup command **on the exact target host** under an authorized account without shell tracing enabled.
8. Open the Runner UI; verify the runner transitions from **Unregistered** to **Online**.
9. Run a **read-only custom pipeline** in sandbox to verify scheduling.
10. Update operational inventory without real secrets, noting the run link and owner.

### 3.3. Special Attention to Process Arguments and `docker inspect`

Some runner setups pass OAuth client ID/secret in **environment variables or command arguments**. Therefore:

- On multi-user machines, permissions to view process lists, Docker metadata, or container inspections can expose credentials.
- Never run `docker inspect` and paste full output into chats/tickets; container environments may hold `OAUTH_CLIENT_SECRET`.
- Never enable `set -x` in startup scripts or verbose logs dumping Authorization headers.
- Never leave plain-text startup commands in shared shell history.
- Use dedicated machines/VMs with tightly restricted SSH, sudo, Docker daemon, and file permissions.
- On shell runners, audit the OS account running jobs; favor least-privilege accounts and isolate hosts by data boundary.

If credentials must exist as arguments visible to local admin/root, treat **the host as a trust boundary** and govern OS/network access tightly. Secured variables do not prevent programs that intentionally encode or print them from leaking values in alternative ways.

## 4. When Credentials Are Lost, Expired, or Suspected Exposed

### 4.1. Three Distinct Scenarios

| Symptom | Classification | Response |
| --- | --- | --- |
| Lost copy of startup command while runner is currently Online | Recoverability issue | Check secret manager backup; prepare to register a replacement runner if restart is needed |
| Runner Offline, logs report OAuth authentication failed/403 | Invalid/revoked credentials or runner identity | Check config, runner UUID, scope; replace runner if safe recovery is impossible |
| Startup command/OAuth secret may be exposed | Security incident | Isolate, stop accepting jobs, create new runner identity, delete old runner, investigate blast radius |

An Offline runner alone does not prove secrets leaked: powered-off hosts, network drops, DNS, proxies, firewalls, or runtime crashes also cause Offline status.

### 4.2. Do Not Confuse “Rotate Token” with “Re-Register Runner”

Atlassian provides a dedicated **Rotate** mechanism for repository/project/workspace **access tokens**; those are API/Git resources. Never assume an access-token Rotate button rotates `OAUTH_CLIENT_SECRET` on an existing runner.

When runner registration credentials are exposed or lost and no safe in-place rotation is available for that identity, the practical procedure is **creating a new runner via Add runner**, retrieving the command with fresh credentials, testing the new runner, and **deleting the old runner registration** under change management. Never claim a “rotate runner OAuth secret” button/endpoint exists unless the current interface explicitly offers it.

### 4.3. Procedure for Replacing a Runner Upon Suspected Credential Exposure

1. **Declare an incident** with owner/security and scope affected runners/repos/workspaces.
2. Inspect active steps, recent deployments, artifacts/logs, and network paths reachable by that runner.
3. Halt new job intake: disable the old runner in the UI if authorized, or schedule host stop per emergency runbook.
4. On a controlled host, create a **new runner** with matching type/labels and **new credentials**.
5. Run a secret-free test on the new runner and verify branch/PR workflows.
6. Update `runs-on` labels if needed; drain/cut over new jobs.
7. **Delete the old runner in Bitbucket** to revoke the registered identity; then stop/remove old software or containers on the host.
8. Audit and rotate **other secrets** the runner/jobs could have touched: repository tokens, deployment tokens, SSH keys, registry credentials, cloud credentials.
9. Scrub the old startup command from improper storage and manage log/backup exposure per retention policies.
10. Document the event, approver, timestamps, and recovery evidence—never publishing raw secret values in reports.

If host compromise is suspected, **never reuse the untrusted host/volumes** to accept new jobs. Rebuild a clean host from trusted sources and reconcile logs and security policies.

## 5. Runner States and Lifecycle

Per Bitbucket Cloud runner troubleshooting docs, states are managed from the Runners page:

| State | Meaning | Common action |
| --- | --- | --- |
| **Unregistered** | Runner object created in Bitbucket, but agent has not yet registered successfully | Run exact startup command; if unregistered for **one week**, it may be auto-deleted |
| **Online** | Runner connected and ready to pick up matching steps | Monitor logs, version, resources, and load |
| **Offline** | Agent unavailable; stopped or disconnected | Check host, process/container, network, OAuth, and logs |
| **Disabled** | Temporarily disabled so scheduler assigns no new steps | Maintenance or isolation; re-enable after inspection |

### 5.1. Practical Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Add runner in Bitbucket"] --> B["Unregistered"]
    B -->|"Run command + authenticate"| C["Online"]
    B -->|"Registration window expires"| H["Registration removed"]
    C -->|"Agent stopped / network lost"| D["Offline"]
    D -->|"Agent + network restored"| C
    C -->|"Disable for maintenance"| E["Disabled"]
    E -->|"Enable after maintenance"| C
    C -->|"Delete registration"| H
    D -->|"Delete registration"| H
    E -->|"Delete registration"| H
    H -->|"If still needed"| A
~~~

This diagram illustrates common admin transitions; actual state transitions depend on API/UI and connectivity. **Disabled does not mean the Docker container/process stops automatically**, and **Offline does not mean credentials are automatically revoked**.

### 5.2. Four Commonly Confused Actions

| Action | On Bitbucket | On host | Revokes registration? |
| --- | --- | --- | --- |
| **Stop process/container** | Runner may turn Offline | Agent stops | **No** |
| **Disable runner** | Scheduler stops assigning new steps | Process may remain running | **No** |
| **Restart runner** | Returns Online after reconnecting | Agent restarts | **No**, if same identity |
| **Delete runner** | Removes runner registration from Bitbucket | **Does not guarantee** host containers/processes/secrets are deleted | **Yes**, for the deleted registration |

**Never delete only the Docker container and assume credentials are revoked.** If secrets remain in backups/startup scripts, copies still exist. Conversely, clicking Delete in the UI does not wipe host disks; both sides must be handled.

### 5.3. Recovering from Offline to Online

When a runner unexpectedly goes Offline:

1. Confirm the exact runner UUID, scope, and labels.
2. Check if the host/VM is powered on with free disk/RAM.
3. For Linux Docker, inspect the container and Docker daemon.
4. For Linux Shell/macOS/Windows, inspect the runner process/service and Java runtime.
5. Check outbound HTTPS/DNS/proxies to Atlassian endpoints per firewall guides.
6. Open `runner.log` and build step logs; look for auth, network, or version errors.
7. If restarting, verify no step is running and maintenance is authorized.
8. Verify the runner returns Online and pass a safe test step.

Never resolve Offline issues by opening all inbound ports or disabling TLS verification without governance. If an internal proxy/CA causes errors, work with networking/security teams to trust the proper certificate.

## 6. Checking Runner Versions

### 6.1. Why Update?

Runners are software executing on organizational infrastructure and must be updated for:

- Security patches and bug fixes.
- Compatibility with Bitbucket Cloud API/protocol updates.
- Docker/runtime/OS support and new features.
- Scheduler, logging, cache/artifact, and resource-handling improvements.

Do not assume Bitbucket Cloud updates automatically update self-hosted runners. **Standard runners require manual operational updates**; documentation notes **Premium runners** offer automatic updates and dedicated features depending on plan/configuration. Check your runner type before planning.

### 6.2. Identifying the Running Version

A step's **Build Setup** log typically shows:

~~~text
Runner name: runner-orders-ci-01
Runner UUID: {EXAMPLE_UUID}
Runner labels: self.hosted, linux, team.orders
Runner version: current: <CURRENT_VERSION> latest: <LATEST_VERSION>
~~~

The values above are placeholders, not current releases. Check all of:

1. Currently running runner version.
2. Latest version published by Atlassian / changelog.
3. Actual Docker image tag or binary in use.
4. Runner type/CPU architecture and compatibility.
5. Host OS, Java, Git, Bash/PowerShell, and Docker versions.
6. Features requiring minimum versions.

Consult the **Runner Changelog** for breaking changes and mandatory upgrades rather than guessing version numbers from archived docs.

### 6.3. Runtime Requirements Evolve Across Versions

Per Atlassian documentation referenced in December 2026:

| Runner type | Selected requirements to cross-check |
| --- | --- |
| **Linux Docker** | 64-bit Linux host, Docker 19.03+, ~8 GB minimum host RAM; runner container needs separate memory |
| **Linux Shell** | Java 11 for runners below V6; **Java 25.0.2+** for V6+ per current docs, Git 2.35+, Bash 3.2+, compatible RAM/OS |
| **Windows** | Windows 10+/Server 2019+, PowerShell 5+, Git 2.35+, compatible Java for runner series |
| **macOS** | macOS Catalina 10.15+ per docs, compatible Git and Java, supported architecture |

**These are illustrative requirements from current docs, not permanent guarantees.** Before upgrading major versions, re-read [Runners — Supported platforms](https://support.atlassian.com/bitbucket-cloud/docs/runners/) and the changelog to verify new runtime needs. Never install Java or Docker directly onto production hosts without assessing workloads and rollback plans.

## 7. Updating a Linux Docker Runner

This section provides shell commands for **operational reference**. Never run directly on a runner executing jobs. Only authorized host administrators may perform updates.

### 7.1. Before the Maintenance Window

1. Inventory runner name/UUID, scope, labels, host, image, version, and owner.
2. Check active pipelines and queued steps; announce the maintenance schedule.
3. If possible, route new jobs to other healthy runners sharing labels or disable scheduling on the runner being updated.
4. Wait for running steps to complete; avoid stopping mid-deployment or migration.
5. Verify the runner startup command remains securely stored and **unexposed**.
6. Retrieve the startup command from the secret manager **without copying it into tickets/logs**.
7. Confirm adequate disk space to pull the new image and prepare a rollback plan.

### 7.2. Inspect Containers Before Stopping

Read-only example:

~~~bash
docker container ls \
  --format "table {{.Names}}\t{{.Image}}\t{{.Status}}"

docker image ls \
  --format "table {{.Repository}}\t{{.Tag}}\t{{.ID}}"
~~~

These commands list container/image metadata **without printing secret-bearing environment variables**. Never run `docker inspect` on the container and share full output.

### 7.3. Stop and Replace the Runner Container

After confirming the exact container name managed by operations:

~~~bash
# Run ONLY AFTER verifying no step is currently executing on the runner.
docker container stop RUNNER_CONTAINER_NAME

# Remove old container; do not arbitrarily delete host volumes or Docker images.
docker container rm RUNNER_CONTAINER_NAME

# Pull current Atlassian runner image:
docker image pull \
  docker-public.packages.atlassian.com/sox/atlassian/bitbucket-pipelines-runner
~~~

Replace `RUNNER_CONTAINER_NAME` with the **verified** real name. The example intentionally avoids `rm -f`, `docker system prune -af`, or deleting volumes because they risk data loss or breaking sibling containers.

Next, use the **startup command securely saved during registration** (or your org's container/secret orchestration) to restart the instance with the **same runner identity** while credentials remain valid. Never reconstruct the full `docker run` command from memory, as you may omit UUID, OAuth settings, mounts, or labels.

### 7.4. Post-Update Verification

1. Open the Runner UI and confirm the runner returns **Online**.
2. Verify runner UUID and labels match pre-update inventory.
3. Confirm the new version in Build Setup or runner logs.
4. Run a read-only sandbox custom pipeline; record timestamps and run link.
5. Confirm the step lands on the intended runner and finishes **Successful**.
6. Watch CPU/RAM/disk, queues, and network errors over a reasonable observation window.
7. Update inventory, changelog notes, and test results.
8. Re-enable full workload intake only once checks pass.

**If the runner fails to come Online**, do not immediately delete its registration; check Docker daemon, credentials, proxy/firewall, image architecture, and logs. If the new release is incompatible, execute your approved rollback or launch a tested replacement runner—never alter multiple variables simultaneously.

## 8. Updating Linux Shell, Windows, and macOS

These runners are not Linux Docker containers by default. Update procedures must follow the actual process and runtime model:

1. Identify the service/process managing the runner (systemd, launchd, Windows Task Scheduler/service, or shell script).
2. Wait for active jobs to finish; restrict new intake/disable the runner during maintenance.
3. Stop only the runner service/process; avoid stopping unrelated Java processes on the host.
4. Back up operational metadata **safely**: runner UUID, labels, service name, working directory, secret reference—never copy secrets into reports.
5. Download the new runner release from Atlassian's source, checking version compatibility and Java/Git/shell requirements.
6. Install/extract per exact OS instructions into the authorized directory.
7. Restart using valid commands/configs, preserving or rotating identity as planned.
8. Verify Online status, logs, and a test step.
9. If incompatible, roll back using the prepared package and notify the owner.

Per Atlassian's runner update documentation:

| Type | Published update source |
| --- | --- |
| Linux Docker | Image at `docker-public.packages.atlassian.com/sox/atlassian/bitbucket-pipelines-runner` |
| Linux Shell / macOS | `https://runners.bitbucket.org/downloads/runner.tar.gz` |
| Windows | `https://runners.bitbucket.org/downloads/runner.zip` |

Never run scripts downloaded from arbitrary URLs with Administrator/root privileges without verifying source and installation steps. On Windows/macOS machines used for build signing, verify certificates/SDKs/toolchains and keychain permissions alongside the runner version.

### 8.1. Why Shell Environments Demand Tighter Management

Linux Shell, macOS, and Windows runners execute scripts directly inside the host environment:

- Jobs can create files outside the workspace.
- Package installations can alter subsequent jobs.
- Credential files may linger if scripts fail to clean up.
- Multiple runners on one host can compete for CPU/RAM/disk or share HOME/caches.
- Users with matching local privileges can read processes/configurations/secrets.

Prefer dedicated hosts, least-privilege accounts, isolated untrusted workloads, verified cleanup, and periodic credential rotation. Never leave a static production SSH private key in the runner's HOME accessible to every PR.

## 9. Rolling Maintenance and Continuity

### 9.1. Why Not Update All Runners Simultaneously?

If every runner carrying a label stops at once, new steps find no Online matching runner. Bitbucket may queue while runners are busy, or fail when no matching Online runner exists. In large workspaces, halting all runners disrupts many repositories/teams.

**Rolling maintenance** workflow:

~~~text
Given two runners sharing labels in the same scope:
  runner-A (Online, old version)
  runner-B (Online, old version)

Step 1: drain/manage queue, place runner-A in maintenance
Step 2: update A, verify Online and passing smoke test
Step 3: shift jobs to A as needed
Step 4: place runner-B in maintenance
Step 5: update B, verify Online and passing smoke test
Step 6: close change, update inventory
~~~

Never promise zero downtime when only **one runner** exists, workflows demand a specialized runner, or long-running steps execute. Announce maintenance windows and expected queue delays per organizational policy.

### 9.2. Avoid Credential Conflicts When Cloning Runners

**One runner identity must never run two agents concurrently.** Every instance needs its own Bitbucket-generated runner UUID/credentials. When cloning a VM or Docker Compose template, never copy the same `RUNNER_UUID` and `OAUTH_CLIENT_SECRET` to a new instance to “scale.”

To add capacity:

1. Create a new runner registration.
2. Capture the new startup command in the UI.
3. Assign labels matching scheduler design.
4. Start on the new host.
5. Verify Online status and scheduling.
6. Only then admit production-serving workloads.

If the organization uses **Premium runners**, runner groups, autoscaling/automatic updates, and advanced management may be available; exact capabilities depend on plan, version, and configuration.

## 10. Disable, Restart, Delete, and Decommission

### 10.1. Disable for Temporary Maintenance

When pausing new work on a runner:

1. Open the right Runners page for the scope.
2. Confirm name, UUID, host, and labels.
3. Inspect currently running steps.
4. Click **Disable** if supported by UI/permissions.
5. Confirm **Disabled** status and that the scheduler stops assigning new steps.
6. Stop the agent/process if maintenance requires it.
7. After work completes, verify host/secrets/version, re-enable, and confirm Online.

**Disabling does not revoke credentials permanently.** Upon secret exposure, execute identity replacement and Delete the old runner.

### 10.2. Restart for Transient Errors

Restarting makes sense when:

- The runner service hung while host/resources/network are healthy.
- The Docker container exited unexpectedly.
- A proxy or version config change requires a restart.
- Credentials are verified valid and the runner has not been deleted.

Before restarting, confirm no critical step is running and evaluate build status impact. When credentials are invalid, repeated restarts accomplish nothing except polluting logs.

### 10.3. Permanently Deleting a Runner

A retired runner must be **decommissioned both on Bitbucket and on the host**. Workflow:

1. Obtain decommission approval and list all repositories/steps depending on its labels.
2. Remove the runner from scheduling or verify an Online replacement exists.
3. Wait for active jobs to finish; stop the agent/process.
4. In the Runner UI, select the exact runner and **Delete** the registration.
5. On the host, remove related containers/services/binaries/workdirs per IT procedure without deleting other runners' data.
6. Purge old secrets/credentials from managed storage and check for lingering copies.
7. Update `runs-on` labels, inventory, and monitoring if no matching runner remains.
8. Verify sandbox/repo pipelines after the change.
9. Archive a record: UUID, owner, reason, date, operator, outcome, and approved log location.

**Deleting the Bitbucket registration** and **removing host processes/containers** are **two distinct actions**. Never perform only one side and declare decommission complete.

### 10.4. When to Replace a Runner Instead of In-Place Repair?

| Situation | Safe action |
| --- | --- |
| Credentials leaked or unauthorized usage suspected | Create new identity, revoke old runner, investigate incident |
| Host suspected compromised | Isolate and rebuild clean host; do not just restart |
| Aging machine fails Java/Docker/OS requirements | Provision replacement host, migrate workloads, then decommission |
| Need to move from repository runner to workspace runner | Create new scoped runner, verify permissions, migrate labels/steps, delete old |
| Minor version update without changing trust boundary | Can update in place after verifying backups/rollback |
| Runner Offline due to transient DNS/proxy issue | Diagnose network first; avoid deleting unnecessarily |

## 11. Labels, Permissions, and Job Config Related to Lifecycle

### 11.1. Steps Dispatched via `runs-on`

Example sandbox Linux Docker runner labeled `self.hosted`, `linux`, `team.orders`. YAML:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    runner-health-check:
      - step:
          name: Safe self-hosted runner check
          runs-on:
            - self.hosted
            - linux
            - team.orders
          script:
            - echo "Runner scheduling test"
            - uname -s
            - test -s README.md
~~~

This is a **custom pipeline**, running only when triggered by authorized users. It performs no deployments, internal queries, or credential printing. On a Linux Shell host, change `linux` to `linux.shell` and ensure shell/runtime compatibility. Windows/macOS require matching labels and shell commands.

**Labels do not grant permissions.** Labels merely help the scheduler pick runners; repository access, pipeline triggers, deployment permissions, and secret access must be governed independently. Never treat `env.prod` as a sufficient security barrier against unauthorized actors.

### 11.2. Changing Runner Names or Labels

Before altering labels:

1. Search for pipeline steps referencing that label across repositories you manage.
2. Create/keep Online runners with compatible labels during the transition window.
3. Update YAML via reviewed PRs rather than uncoordinated bulk edits.
4. Confirm steps land on the intended runner without queuing/failing for no match.
5. Remove deprecated labels only after confirming zero remaining dependencies.

Especially for workspace runners, a label change can impact **multiple repositories**. Do not check one green pipeline and assume the entire workspace migrated safely.

## 12. Managing Runners via the Bitbucket Cloud REST API

### 12.1. Read Endpoints

Bitbucket Cloud REST API 2.0 exposes endpoints to **list**, **read**, **create**, **update**, and **delete** runners. This lesson uses **GET** only to avoid modifying live environments.

| Goal | HTTP method and endpoint |
| --- | --- |
| List repository runners | `GET /repositories/{workspace}/{repo_slug}/pipelines-config/runners` |
| Get repository runner by UUID | `GET /repositories/{workspace}/{repo_slug}/pipelines-config/runners/{runner_uuid}` |
| List workspace runners | `GET /workspaces/{workspace}/pipelines-config/runners` |
| Get workspace runner by UUID | `GET /workspaces/{workspace}/pipelines-config/runners/{runner_uuid}` |
| Update runner (admin only) | `PUT /.../runners/{runner_uuid}` |
| Delete runner (admin only) | `DELETE /.../runners/{runner_uuid}` |

API prefix: `https://api.bitbucket.org/2.0`. Avoid confusing `pipelines-config` with `pipelines_config` used by certain other API groups; runner endpoints use a **hyphen**.

### 12.2. API Token Scopes

| Need | API token scope | OAuth/Connect app scope |
| --- | --- | --- |
| Read runners | `read:runner:bitbucket` | `runner` |
| Create/update runners | `read:runner:bitbucket` and `write:runner:bitbucket` per endpoint | `runner:write` |
| Delete runners | `write:runner:bitbucket` per endpoint | `runner:write` |

In addition to scopes, the identity must hold permissions on the target repository/workspace. **Never use a runner's OAuth client secret as an administrative REST API token.** Monitoring jobs only need metadata read access and must not hold Write/Delete scopes.

### 12.3. Read-Only GET Examples Without Exposing Tokens

Assume a valid **read-only administrative API token** is provided via a secret manager. Requests below use placeholders; never commit real secrets into Markdown files:

~~~http
GET https://api.bitbucket.org/2.0/workspaces/team-platform/pipelines-config/runners
Authorization: Bearer <READ_ONLY_API_TOKEN>
Accept: application/json
~~~

~~~http
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines-config/runners/{runner_uuid}
Authorization: Bearer <READ_ONLY_API_TOKEN>
Accept: application/json
~~~

Responses return metadata such as `uuid`, `name`, `labels`, `state`, `created_on`, `updated_on`, and `oauth_client`. Do not print the entire `oauth_client` object needlessly; extract only safe inventory fields to avoid leaking authentication details. Lists may be **paginated**—follow `next` until exhausted.

### 12.4. Caution When Automating Runner Administration

When automation tools hold Write runner rights:

- A DELETE call with a wrong UUID can wipe out scheduling capacity.
- Altering state/labels can affect multiple repositories.
- Never update runner registrations via API without backups and recovery plans.
- Enforce approvals, dry-runs, audit logs, and least-privilege scopes.
- Never write automation that deletes Offline runners automatically, as they may simply be under maintenance.
- When automating decommissioning via API, remember to remove host resources/secrets too; API DELETE does not clean hosts.

This lesson **omits copy-pasteable DELETE commands** to reduce the risk of learners accidentally deleting real runners.

## 13. Monitoring Runners and Logs

### 13.1. Three Observation Layers

| Layer | Data | Purpose |
| --- | --- | --- |
| **Runner UI/API** | Online/Offline/Disabled, UUID, labels, version if exposed | Detect unavailable runners |
| **Host / `runner.log`** | Agent messages, OAuth, network, container, or runtime events | Find infrastructure root causes |
| **Pipeline step logs** | Build Setup, script output, runner name/UUID | Diagnose failures of a specific job |

Build logs are normally viewed in **Repository → Pipelines → run → step**. Per Atlassian, build/service logs are purged from the runner host after step completion per product behavior; runner agent logs persist depending on OS and working directory. Do not assume all logs live in one place.

### 13.2. Locating `runner.log`

Common documented locations:

- Linux Docker: working directory such as `/tmp/<runnerUuid>/runner.log`, unless `WORKING_DIRECTORY` was changed.
- Linux/macOS Shell: runner install dir, typically `atlassian-bitbucket-pipelines-runner/temp/<runnerUuid>/runner.log`.
- Windows: equivalent path under `atlassian-bitbucket-pipelines-runner\temp\<runnerUuid>\runner.log`.

Secret-free inspection example on Linux:

~~~bash
# Adjust path to match your configured working directory.
tail -n 80 /tmp/EXAMPLE_RUNNER_UUID/runner.log
~~~

**Before sharing logs**, inspect and redact tokens, Authorization headers, sensitive file paths, private addresses if needed, usernames, and customer data. Never share raw `docker inspect` output or full environment dumps just to check versions.

### 13.3. Signals Worth Alerting On

- Runner flips Online → Offline unexpectedly, or stays Offline past threshold.
- Runner remains outdated past scheduled maintenance window.
- Repeated OAuth/401/403 authentication errors.
- Queues for steps matching specific labels grow or wait too long.
- Full disk, OOM, container crash-loops, Java/PowerShell/Git failures.
- Runner attached to unintended repository or unauthorized label edits.
- Credentials detected in logs/issues/chats.
- Registered runner stays Unregistered for too long.
- Multiple agents sharing the same runner UUID causing conflicts.

Do not alert on every Failed step as a runner error: unit test failures in source code differ from infrastructure incidents. Classify **test failures**, **runner unavailability**, **authentication issues**, and **resource exhaustion** separately.

## 14. Troubleshooting by Symptom

| Symptom | Possible cause | Safe remediation |
| --- | --- | --- |
| Stuck **Unregistered** | Command not run, wrong host, missing credentials | Verify registration within expiry window; generate new command if needed |
| **Offline** after host reboot | Agent/service not configured for autostart | Check service manager, startup logs, and permissions |
| **Disabled** | Admin paused the runner | Verify maintenance/incident; re-enable only when authorized |
| **OAuth 401/403** | Wrong credentials, deleted runner identity, duplicate UUID | Verify registration; create new runner with fresh credentials if needed |
| **No matching runner** | Wrong `runs-on` labels, runner Offline, or different scope | Compare labels and repo/workspace; never delete arbitrarily |
| **Long step queues** | Runners busy or queue/concurrency caps | Inspect capacity, active steps, maintenance schedule |
| **Fails after update** | Wrong Docker image architecture, Java/Git/Bash errors, proxy | Check compatibility, runner logs, and changelog |
| **Docker container name conflict** | Old container still holds the name | Verify container and job state before stop/remove |
| **Docker Hub rate limit** | Excessive image pulls | Managed registry mirror/cache or authenticated registry |
| **No space left on device** | Images/caches/logs filled disk | Monitor and clean safely within scope—never prune entire shared hosts recklessly |
| **Builds start yet tool missing** | Image/host missing runtime, PATH overridden | Inspect image, PATH, and dependencies |
| **Shell job breaks next job** | Shared filesystem/host side effects | Isolate hosts, clean up, and restrict job rights |
| **Credentials leaked in logs** | Tracing enabled, env/inspect dumped, or buggy script | Stop sharing, rotate/revoke per secret type, hold incident review |
| **Outdated runner version** | Missing update cadence, stale image/binary | Schedule maintenance; update and re-verify |
| **API 403 on GET runners** | API token lacks `read:runner:bitbucket` or permissions | Grant exact read scope/permissions—avoid blanket Admin |
| **API does not list runner** | Wrong repository/workspace scope or runner deleted | Verify UUID, endpoint, and permissions |

### 14.1. Quick Diagnostic Flow

~~~text
Step not scheduled onto a runner?
│
├── Right workspace/repository and runner scope?
├── Does runs-on have all exact labels (self.hosted + OS + custom)?
├── Runner Online? If Disabled/Offline → check owner and host.
├── Other runners busy? → check queue/concurrency.
└── Runner Online yet not picking up jobs:
    ├── OAuth/network errors in runner.log?
    ├── Version/runtime still supported?
    ├── Proxy/firewall/DNS/SSL working?
    └── Duplicate UUID/identity or deleted?
~~~

**Rule:** Never let learners edit live credentials or run stop/delete commands on hosts without owner approval, recovery plans, and incident evidence.

## 15. Practical Scenarios

### 15.1. Changing Runner Administrator

A DevOps engineer leaves the project after previously storing the startup command in a personal folder.

Action plan:

1. Identify the new owner and host infrastructure.
2. Audit OS, SSH, Docker, and secret manager permissions.
3. Verify whether credentials reside in an approved management vault or only on a personal laptop.
4. Revoke the departing employee's access per IAM offboarding.
5. If credentials cannot be verified or may have been copied, **replace the runner identity** and revoke the old runner.
6. Hand off inventory/logs/recovery plans to the new owner.
7. Run a test pipeline confirming repository CI still works.

Changing only the employee's Bitbucket password does not invalidate separately saved runner credentials.

### 15.2. Upgrading Versions During Active Builds

Runner A is running a long release build; Runner B is Online with identical labels.

Action plan: drain new jobs, wait for A to finish, update A, confirm Online and pass a smoke test; then update B. Never stop container A mid-database-deployment just because a new release notification arrived.

### 15.3. Suspected OAuth Credential Exposure in a Ticket

A screenshot of a Docker startup command potentially exposing `OAUTH_CLIENT_SECRET` was attached to an overly visible ticket.

Action plan: restrict ticket permissions, notify Security, isolate old runner, create new runner, verify, Delete old registration; audit host/network/CI logs and other touched secrets. Never treat deleting the screenshot as closing the incident.

### 15.4. Runner Online Yet Pipeline Does Not Run

PR contains:

~~~yaml
pipelines:
  custom:
    runner-smoke:
      - step:
          runs-on:
            - self.hosted
            - linux
            - team.payments
          script:
            - echo "Hello from sandbox"
~~~

The actual runner holds labels `self.hosted`, `linux`, `team.orders`. Despite being Online, the scheduler finds no runner matching **all** labels. Fix `runs-on` or labels per design and code review. Never tack on an extra label “for convenience” to let Payments code run on Orders hosts if trust boundaries forbid it.

## 16. Lab Exercise A — Secret-Free Runner Inventory

**Use only sandbox runners or read-only data authorized by the owner.** Without Admin rights, complete using illustrative data; never request elevated rights solely for an exercise.

1. Open Repository settings → Pipelines → Runners or Workspace settings → Pipelines → Workspace runners.
2. Record name, scope, UUID (if permitted), type, labels, and state.
3. Find the running version via Build Setup/appropriate logs.
4. Cross-check runner type prerequisites against inventory records.
5. Confirm owner, host location, and maintenance plan.
6. Never copy token-bearing startup commands or OAuth-secret logs into the table.

| Field | Sample result |
| --- | --- |
| Name | runner-lab-01 |
| Scope | Sandbox repository |
| Type | Linux Docker |
| Labels | self.hosted, linux, training.ci |
| State | Online |
| Version | Read from logs, not guessed |
| Host | Platform-managed Sandbox VM |
| Secret location | Secret manager reference, no raw value |
| Last test | Sandbox run link |

### Post-Exercise A Questions

- If a runner is Online yet every build in another repository fails for label mismatch, where might the cause lie?
- How do workspace runners differ from repository runners in sharing boundaries and security risks?

## 17. Lab Exercise B — Testing Scheduling

This exercise requires an Online sandbox runner with matching labels. **Never edit production runners** if unauthorized.

Illustrative YAML:

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    check-runner-lifecycle:
      - step:
          name: Runner health smoke test
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - echo "Runner smoke test started"
            - test -s README.md
            - echo "Runner smoke test completed"
~~~

Steps:

1. Confirm `README.md` is non-empty and YAML is committed on a sandbox branch.
2. In Pipelines select **Run pipeline**, sandbox branch, and `check-runner-lifecycle`.
3. Open run → step → Build Setup/logs.
4. Confirm the step ran on the expected runner name/UUID.
5. Confirm logs show both smoke test lines and status **Successful**.
6. Cross-check runner state on the Runners page after the run.
7. Record run URL, commit hash, runner UUID, and timestamps; record no secrets.
8. Do not add commands dumping environment variables to “prove” credentials.

**If the step does not run:** inspect type labels, scope, runner Online state, queues, and quotas. Do not rush to create a new runner before ruling out label errors.

## 18. Lab Exercise C — Planning Upgrades and Credential Replacement

Exercise C is a **tabletop exercise**; do not run stop/delete commands on real hosts.

### 18.1. Scenario

Workspace has two runners sharing labels:

~~~text
runner-lab-A: Online, Linux Docker, old version
runner-lab-B: Online, Linux Docker, old version

CI pipeline uses:
  self.hosted
  linux
  training.ci
~~~

### 18.2. Write the Change Plan

1. Record owner, runner IDs, hosts, and labels.
2. Record current/latest version and changelog link.
3. Choose order A → B; check build queues and maintenance window.
4. Identify secure storage for startup commands and rollback steps.
5. Plan disable/drain for A, stop/remove exact container name, pull image, restart.
6. Define Online + passing smoke test criteria before proceeding to B.
7. If A's test fails, specify rollback/replacement instead of continuing to B.
8. Describe post-change review and inventory updates.
9. For the case where **A's credentials leaked**, replace the in-place update plan with **create new registration → verify → remove old registration/host resources**.
10. Document downtime risks, secret risks, and required approvers.

### 18.3. Acceptance Table Template

| Criterion | Before change | After change |
| --- | --- | --- |
| A, B state | Online | Online |
| Version | Old, recorded | New, verified in logs |
| Labels | Recorded | Preserved or changed per change plan |
| CI workload | Running normally | Smoke tests and CI keep passing |
| Runner credentials | Governed | Unexposed; identity rotated if needed |
| Build queue | Within acceptable limits | Unblocked without losing compatible runners |
| Runtime | Meets old version | Meets new version |
| Security | No privilege creep | No unplanned privileges/secrets introduced |
| Evidence | Run links and inventory | Run links, approvals, and change log |

## 19. Self-Check Questions

1. Why is a runner part of CI/CD infrastructure rather than a Git permission?
2. How do repository runners and workspace runners differ in usage scope?
3. What credential type does a runner startup command contain, and why must it never be committed to Git?
4. Can an administrative API token directly replace a runner host's OAuth secret?
5. Why should the same runner UUID/credentials not run on two hosts concurrently?
6. Why can full `docker inspect` output become a secret leak vector?
7. What does **Unregistered** mean? What can happen after one week without registering?
8. How do **Offline** and **Disabled** differ?
9. Does stopping a container revoke runner registration?
10. Does deleting a runner on Bitbucket automatically wipe filesystems/secrets on the host?
11. When OAuth secret exposure is detected, why is restarting insufficient?
12. Why inspect the runner changelog before upgrading major versions?
13. Why are shell runners riskier when executing untrusted code?
14. On Linux Shell/Windows/macOS, why do Java/Git/shell versions correlate with runner version?
15. Why update runners rolling one-by-one rather than shutting down the whole pool at once?
16. Is `runs-on` used to grant permissions or to select runners with matching labels?
17. If a runner is Online yet a step misses labels, what should you investigate?
18. Which REST API lists workspace runners, and what read scope is required?
19. Why should read-only runner observers not hold Write/Delete scopes?
20. During decommissioning, why handle both registration and host resources?
21. If a runner goes Offline due to DNS, must you rotate credentials immediately?
22. Why does a green pipeline build not prove a host is secure or authorize production deployment?

### Key Answer Hints

- **Q4:** No. Runner OAuth credentials are the agent's identity; API tokens are for tooling/APIs with their own lifecycle.
- **Q7:** Runner created but registration not yet executed; may be auto-removed after one week.
- **Q8:** Offline means disconnected/unavailable; Disabled actively blocks the scheduler from assigning steps.
- **Q9:** No; stopping only halts the process/container.
- **Q10:** No; host and secrets require separate cleanup.
- **Q16:** Selects matching runners by label; not a permission or approval.
- **Q18:** `GET /workspaces/{workspace}/pipelines-config/runners`; API token scope `read:runner:bitbucket`.
- **Q20:** Cleaning only one side does not guarantee the other side is purged/identity revoked.

## 20. Long-Term Operations Readiness Checklist

- [ ] Runner has a clear owner; name/UUID/scope/type/labels/host inventoried.
- [ ] Repository/workspace scope chosen by trust boundary, not convenience alone.
- [ ] OAuth registration credentials stored safely; absent from Git/chat/tickets/logs.
- [ ] Admin/monitoring API tokens issued with least-privilege scopes and separate lifecycles.
- [ ] Pipeline registry/cloud/SSH secrets scoped and rotated independently.
- [ ] Host hardened: SSH/sudo/Docker access, networking, OS patches, and user permissions.
- [ ] For Shell runners, direct host execution risks assessed.
- [ ] For Docker runners, container mounts, Docker daemon, and disk cleanup evaluated.
- [ ] **Online** status verified alongside a secret-free smoke test.
- [ ] Operators can distinguish Unregistered/Online/Offline/Disabled and respond per state.
- [ ] Process exists to check runner versions and review changelogs.
- [ ] Java/Docker/Git/PowerShell/Bash versions verified against runner version prerequisites.
- [ ] Regular update cadence, maintenance windows, rollbacks, and spare capacity planned.
- [ ] Active deployment steps never halted during maintenance unless under approved emergency.
- [ ] Same OAuth credentials/UUID never reused across concurrent hosts.
- [ ] Runbook exists for identity replacement and Delete registration upon credential exposure.
- [ ] Decommission workflow covers **both Bitbucket registration and host resources**.
- [ ] Logs/monitoring controlled with redaction practices during bug reports.
- [ ] `runs-on` YAML reviewed; labels never mistaken for security controls.
- [ ] CI/PR merge checks verified; runners never used to bypass code reviews or deployment approvals.
- [ ] Admins understand Premium runner limits/capabilities before enabling autoscale/automatic updates.
- [ ] No Delete/Stop/Rotate executed on production without authorization and change plans.

## Official References

- [Atlassian Support — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): concepts, runner types, OS/runtime prerequisites, scopes, and Premium capabilities.
- [Atlassian Support — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): creating repository/workspace runners, labels, startup commands, and creation-time-only OAuth credentials.
- [Atlassian Support — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels, Linux/Windows/macOS, and version-dependent Premium features.
- [Atlassian Support — Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): Docker prerequisites, runner startup, and working directories.
- [Atlassian Support — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): Java/Git/Bash prerequisites, shell environment and credential risks.
- [Atlassian Support — Updating a runner version](https://support.atlassian.com/bitbucket-cloud/kb/updating-a-runner-version/): stop → update → start workflow for Docker, Shell, Windows, and macOS.
- [Atlassian Support — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): runner states, log locations, and common errors.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): GET/PUT/DELETE repository and workspace runners, token scopes.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): managing variables, secured values, deployment scopes, and masking limits.
- [Atlassian Support — Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): repository access token lifecycle **differs** from runner registration credentials.
- [Atlassian Runner Changelog](https://runners.bitbucket.org/): verify versions, features, and bug fixes prior to upgrading.

> **Remember:** A runner operates safely when it has a **unique identity, guarded credentials, compatible version, monitored state, maintenance cadence, and complete decommission plan**. Never confuse stopping with deleting, runner OAuth with API tokens, or Online status with permission to run arbitrary code. Govern both the Bitbucket registration and the execution host across the full CI/CD lifecycle.
