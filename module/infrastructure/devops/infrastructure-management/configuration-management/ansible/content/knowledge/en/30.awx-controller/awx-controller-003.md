# Linking Projects with Git Repositories and Managing Content Versions

When operating Ansible on a personal workstation, an administrator can run `ansible-playbook` directly from a source directory. In multi-team, multi-host environments, that approach becomes hard to control: it is unclear who just ran which playbook version, whether roles and collections match tested versions, and whether a production run used approved code.

**AWX** and **Red Hat Ansible Automation Controller** address part of this problem by placing operational components into a centralized system: a **Project** connects the Ansible content repository, **Inventory** defines target hosts, **Credential** provides authentication details, **Execution Environment** supplies the runtime, and **Job Template** describes how to launch a playbook.

This lesson belongs to the **AWX and Controller** chapter and focuses on **linking a Project to a Git repository and managing content versions**. This forms the foundation for reusing playbooks, roles, collections, inventories, Jinja2, and Ansible Vault consistently across environments.

After this lesson, you can create a Git-backed Project, sync content safely, choose branch/tag/commit strategies, manage collection/role and Execution Environment dependencies, link a Project to a Job Template, and trace the exact revision used when a job ran.

## 1. A Project is not a Job Template

In AWX/Controller, a **Project** represents a source of Ansible automation content. Content can come from Git and is fetched by Controller during a **Project Update / SCM Sync** step. After a successful sync, Controller can locate playbooks inside the Project directory for Job Templates to reference.

| Component | Responsibility | Example |
| --- | --- | --- |
| **Project** | Connect and update source content | Git repo `platform/ansible-config` |
| **Inventory** | Define hosts, groups, and inventory variables | Staging `web` group |
| **Credential** | Grant access for Git, SSH/WinRM, Vault, or external services | SCM SSH key, Machine credential, Vault credential |
| **Execution Environment (EE)** | Supply packaged Ansible, Python, libraries, and collections | Image running Linux configuration jobs |
| **Job Template** | Link Project + playbook + inventory + credential and run options | "Configure staging web" |
| **Job** | One specific execution of a Job Template | Job #1042, success/failure result |

```mermaid
flowchart TD
    G["Git repository"] --> P["Project: SCM Sync"]
    P --> S["Playbook content at a revision"]
    S --> T["Job Template"]
    I["Inventory"] --> T
    C["Machine/Vault credentials"] --> T
    E["Execution Environment"] --> T
    T --> J["Executed Job"]
    J --> R["Task events, recap, and SCM revision"]
```

**Distinguish two events:** Project sync only **fetches and prepares Ansible content**; it does not execute configuration tasks on hosts. Launching a Job is what executes the playbook against the selected inventory and credentials.

For example, when modifying `roles/webapp/tasks/main.yml` in Git, AWX will not use the new content until the Project is synced. Conversely, a synced Project does not mean target hosts have been updated.

## 2. Git repository structure for AWX/Controller

An Ansible repository suited for Controller should keep playbooks in clear locations, internal roles structured to Ansible standards, dependency manifests, and operational documentation.

```text
ansible-config/
├── README.md
├── ansible.cfg
├── playbooks/
│   ├── configure-web.yml
│   └── verify-web.yml
├── roles/
│   ├── web_config/
│   │   ├── defaults/
│   │   │   └── main.yml
│   │   ├── tasks/
│   │   │   └── main.yml
│   │   └── templates/
│   │       └── web.conf.j2
│   └── requirements.yml
├── collections/
│   └── requirements.yml
└── inventories/
    ├── staging/
    │   └── hosts.yml
    └── production/
        └── hosts.yml
```

In practice, an AWX Inventory can also be created or synced separately via an Inventory Source. **A Git Project does not automatically turn every `inventories/` file in the repository into an AWX Inventory.** Administrators must select the inventory source, configure import/sync if needed, and attach the right Inventory to the Job Template.

Do not store passwords, tokens, or private SSH keys in the repository. Non-sensitive variables can live in `group_vars`/`host_vars`; secrets should be provided via Vault/secret managers or Controller Credentials according to policy and playbook needs.

### 2.1. Shared playbook and role

Example playbook configuring a file for a demo app on the Linux `web` group:

**`playbooks/configure-web.yml`**

```yaml
---
- name: Create consistent web configuration
  hosts: web
  become: true
  gather_facts: false

  roles:
    - role: web_config
```

**`roles/web_config/defaults/main.yml`**

```yaml
---
web_config_dir: /etc/demo-web
web_listen_port: 8080
web_log_level: info
```

**`roles/web_config/tasks/main.yml`**

```yaml
---
- name: Verify declared port is valid
  ansible.builtin.assert:
    that:
      - web_listen_port | int >= 1
      - web_listen_port | int <= 65535
    fail_msg: "web_listen_port must be in range 1..65535"

- name: Ensure configuration directory exists
  ansible.builtin.file:
    path: "{{ web_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render application configuration
  ansible.builtin.template:
    src: web.conf.j2
    dest: "{{ web_config_dir }}/web.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/web_config/templates/web.conf.j2`**

```jinja2
listen_port = {{ web_listen_port }}
log_level = {{ web_log_level }}
```

This role **only creates a config file**; it does not install or start a real demo service. This keeps the example focused on how a Project manages code without implicitly assuming a service exists. In real deployments, add packages, services, handlers, health checks, and appropriate rollback steps.

Before putting the playbook into AWX, you can run a syntax check from the checked-out repository:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check
```

To actually run against hosts, you need an inventory with group `web`, network connectivity, and appropriate `become` privileges. Never test on production before staging verification.

## 3. Information to prepare before creating a Project

Before creating a Project in AWX/Controller, verify:

1. **Git repository:** accurate URL, reachable from Controller, containing a valid Ansible repository.
2. **Organization:** the Project belongs to the chosen organization and follows its administrative permissions.
3. **Git ref:** intended branch/tag/commit, branch protection, and pre-merge review workflow.
4. **SCM Credential:** if the repo is private, an account or key with **read-only** access; URL must not embed passwords/tokens.
5. **Connectivity:** Controller has DNS, routing, and TLS/SSH host-key trust to the Git server.
6. **Execution Environment:** a compatible image selected/provided with Ansible and required modules.
7. **External dependencies:** collections, roles, Python packages, and Automation Hub/Galaxy sources must have managed versions.
8. **Target Inventory/Credentials:** separated from Git-fetch credentials; identify lab/staging environments before launching jobs.

Example internal Git repo URL:

```text
https://git.example.invalid/platform/ansible-config.git
```

The `example.invalid` address is a placeholder, not a live service. For SSH, you can use `git@git.example.invalid:platform/ansible-config.git`. The SCM Credential authentication method must match the URL type and Git server policy.

**Do not disable TLS certificate or host-key verification just to sync faster.** If Controller does not trust an internal CA or SSH host key, configure trust properly through platform-supported mechanisms.

## 4. Linking a Project with Git in the AWX/Controller UI

Menu names may vary by AWX/Automation Controller version and user permissions. The typical flow is:

1. Open **Projects** under automation resources and choose **Add/Create**.
2. Enter a clear **Name**, e.g., `platform-ansible-config`, and select an **Organization**.
3. Set **Source Control Type = Git**.
4. Enter the **Source Control URL** of the Git repo.
5. Select a **Source Control Credential** if the repo requires authentication.
6. Enter the **Source Control Branch/Tag/Commit**, such as `main` for a test project or a pinned Git revision.
7. Choose update policies such as **Update Revision on Launch**, **Clean**, **Delete on Update**, **Update Cache Timeout** if supported by the version and needed.
8. Save the Project, run **Sync**, and verify the update status.

```mermaid
flowchart TD
    A["Create Project"] --> B["Git URL + credential + ref"]
    B --> C["Save"]
    C --> D["SCM Update/Sync"]
    D --> E{"Sync successful?"}
    E -- "No" --> F["Check logs, permissions, and connectivity"]
    F --> B
    E -- "Yes" --> G["Record SCM revision"]
    G --> H["Use Project in Job Template"]
```

After syncing, verify that the Project Update succeeded, check the playbook list detected by Controller, and inspect the **actual SCM revision**. Do not treat entering `SCM Branch: main` as proof that Controller pulled the latest commit.

### 4.1. Effects of sync options

| Common option | Operational meaning | Things to watch out for |
| --- | --- | --- |
| **SCM Branch/Tag/Commit** | Selects Git ref to fetch content | Branches move; tags can also be moved if unprotected |
| **Update Revision on Launch** | Requests checking/updating revision on job launch | Depends on cache options and version scheduling mechanics |
| **Update Cache Timeout** | Throttles overly frequent SCM updates | Jobs may use the most recently synced revision within the cache window |
| **Clean** | Discards local workspace changes/files per Controller rules | Never use the Project workspace as a working data store |
| **Delete on Update** | Recreates SCM workspace during update per policy | Increases clone time and removes files generated outside Git |
| **Track Submodules** | Pulls submodules when repo uses Git submodule dependencies | Private submodules require separate credentials and permissions |
| **Allow Branch Override** | Allows certain jobs/templates to pick a ref other than default | Risk of running unreviewed branches if permissions are too broad |

Option names and availability vary by product version. Consult the docs for your specific Controller, especially options affecting which revision is picked before a job runs.

**Important:** "Update Revision on Launch" is not a promise that every run uses the exact same commit. On the contrary, if the ref is a branch with new commits, consecutive runs may use different code. Always record **the revision used per job** and apply a suitable pinning strategy.

## 5. Branch, tag, and commit SHA: what to pick per environment?

A Project can point to a **moving branch**, a **release tag**, or a **specific commit**. Each trades convenience for exact reproducibility.

| Git ref | Characteristics | Stability | Control requirements |
| --- | --- | --- | --- |
| `main` or `develop` | Branch pointing to latest commit after merges | Mutable | Review/CI, check revision after sync |
| `release/1.4` | Release branch for a stable line | Still mutable | Cherry-pick process and branch permissions |
| `v1.4.2` | Tag marking a release milestone by convention | Stable if protected | Prevent/control force-moving tags |
| Full commit SHA | Selects a specific code snapshot | Very explicit at source level | Store and cross-check commit, ensure object remains reachable |

Example:

```text
develop ------------ A -- B -- C
main --------------- A ------ D
release/1.4 -------- A -- R1 -- R2
tag v1.4.2 -------------------- R2
commit 4f9b... ---------------- R2
```

**Usage recommendations:**

- **Development:** a reviewed branch supports continuous change testing.
- **Staging:** a release branch or CI-validated commit verifies release candidates.
- **Production:** an approved immutable tag or commit SHA provides reproducibility and traceable rollback.

This is a governance principle, not a rule requiring three separate Projects on every Controller. You can share one repo across multiple Projects or Job Templates, provided you clearly manage **ref + override permissions + environment**.

### 5.1. Pinning a revision is not pinning all dependencies

Even when a Project is pinned to one commit, runs can still differ if:

- `collections/requirements.yml` uses broad version ranges or dependency sources change.
- External Git roles point to a branch instead of an immutable commit.
- The Execution Environment points to a mutable image tag.
- Cloud services, package repositories, or dynamic inventories change.
- `-e` variables, Vault secrets, or API-fetched data change over time.

Hence, **a Git revision is necessary but insufficient** to reproduce automation outcomes exactly.

## 6. Git sources must have a change control process

To ensure a Project pulls trustworthy code, the repository should enforce:

- Branch protection, reviews, and CI checks before merging into deployment branches.
- Tag/release management policies preventing arbitrary movement of release tags.
- Syntax checks, linting, tests, secret/malware scanning, and dependency checks.
- Commit messages, PRs/change requests, and changelogs explaining changes.
- Separation of privileges: developers can propose changes via PR without automatically holding permission to run production.

Example change flow:

```mermaid
flowchart LR
    A["Commit on feature branch"] --> B["Pull request"]
    B --> C["Review + CI"]
    C --> D["Merge / release tag"]
    D --> E["AWX Project Sync"]
    E --> F["Staging Job Template"]
    F --> G["Health/approval"]
    G --> H["Production Job with approved ref"]
```

Having permission to **update Git** does not mean an account should have permission to **edit Job Templates, attach Machine Credentials, or launch production**. Separating privileges prevents someone from altering a playbook and immediately executing it with elevated credentials without review.

## 7. Distinguishing Git SCM Credentials from Host Execution Credentials

Two authentication types are frequently confused:

| Credential | Used at stage | Least privilege |
| --- | --- | --- |
| **Source Control Credential** | Project sync fetching Git repository | Read access to repo and needed submodules |
| **Machine Credential** | Job connecting via SSH/WinRM to target hosts | Scoped only to required hosts, accounts, and privileges |
| **Vault Credential** | Job decrypting Ansible Vault when needed | Scoped only to environment-appropriate secrets |
| **Galaxy/Automation Hub Credential** | Downloading collection dependencies from private registries | Read-only for permitted packages |
| **Cloud/API Credential** | Inventory sync or modules calling cloud APIs | Read/modify access strictly as required |

Example private repo over Git SSH:

```text
Project SCM URL: git@git.example.invalid:platform/ansible-config.git
Project SCM Credential: read-only Git credential
Job Machine Credential: SSH credential to staging VMs
Job Vault Credential: credential for staging secrets
```

Never use a production administrative SSH key as the Git fetch key. When storing credentials in Controller, rely on platform Credential objects, RBAC, and secret encryption/managers; never copy private keys into Git or extra vars.

Some releases support external secret manager integrations. Provisioning and rotating credentials depend on version and organizational policy; the rule of thumb is **never put secrets in URLs or dependency requirement files**.

## 8. How are Project collection and role dependencies managed?

When playbooks use modules from external collections, Git files are where **required versions** are declared. Some AWX/Automation Controller versions support downloading roles and collections via properly placed requirements files in the Project, if auto-dependency download is enabled and the runtime can reach the package source.

Two standard paths:

```text
ansible-config/
├── collections/
│   └── requirements.yml
└── roles/
    └── requirements.yml
```

### 8.1. Pinning collection versions

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: acme.platform
    version: "==1.3.0"
```

This example assumes the organization published internal collection `acme.platform` version `1.3.0` to a readable Automation Hub. In real environments, replace names and versions with existing, tested packages.

Using a version range like `>=1.3.0,<2.0.0` lets the installer pick newer versions on subsequent syncs. For reproducible pipelines, **pinning an exact version** and keeping immutable artifacts in an internal repository is safer.

Key considerations:

- Controller must be configured with the right Galaxy/Automation Hub source and a read credential if private.
- Auto-downloading collections via `requirements.yml` depends on Controller settings and version.
- A successful Project sync does not guarantee all Python libraries or OS executables required by plugins are installed.
- If a collection has transitive dependencies, ensure the resolver and repository have all permitted versions.

### 8.2. Pinning roles outside collections

**`roles/requirements.yml`**

```yaml
---
roles:
  - name: baseline
    src: https://git.example.invalid/platform/ansible-role-baseline.git
    scm: git
    version: v2.4.0
```

The URL is illustrative. `v2.4.0` is a role repository tag and can be moved if the repository lacks tag protection. For strict immutability, use a commit SHA or verified artifact version. Roles packaged inside a collection like `acme.platform.os_baseline` are managed via the **collection version**, without needing duplicate entries in `roles/requirements.yml`.

**A Project's SCM Credential cannot necessarily pull every external Git role or private submodule.** Verify how the system supplies credentials for separate dependencies and avoid embedding tokens in `src`.

### 8.3. Does fetching dependencies equal running the playbook?

No. Project sync and fetching collections/roles only **prepare code and plugins**. The Execution Environment must have a compatible runtime; the Job Template still needs an inventory, machine credential, playbook, and launch permissions.

When a dependency is missing on the runner or outside the job's collection path, tasks can fail with **couldn't resolve module/action** or missing role errors even though Project sync completed. Check the **dependency installation path, EE image, and Ansible Core version**.

## 9. Execution Environment and version reproducibility

In modern AWX/Controller, jobs usually run inside an **Execution Environment (EE)** — a container image containing a Python/Ansible runtime along with collections, SDKs, system libraries, and necessary tools.

Suppose Project `ansible-config` is pinned to commit `abc123...`. Two jobs can still behave differently when EEs differ:

| Job | Project revision | EE image | Potential difference |
| --- | --- | --- | --- |
| A | Same commit X | Image with Ansible Core version A | Parsers, plugins, dependencies may differ |
| B | Same commit X | Image with Ansible Core version B | Module behavior or libraries may change |

Variables like `ansible-core`, Python, `pywinrm`, cloud SDKs, and collection versions must be controlled in the actual runtime.

A best practice is to **build a tested EE, publish it with clear tags/digests, and pin the EE in the Job Template**. When high reproducibility is required, record the **image digest** rather than a tag alone that might later be overwritten.

Distinguish clearly:

- **Project Git revision:** identifies playbooks, roles, and requirements files at sync time.
- **Execution Environment version/digest:** identifies the runtime and dependencies baked into the image.
- **Dependencies downloaded at Project Update:** collections/roles may reside in Controller-managed locations depending on config, not necessarily inside the EE image.
- **Inventory and Credentials:** define hosts, variables, and access, which do not live entirely inside the Git revision.

**Requirements files only declare requested versions.** To confirm the real versions used by a job, inspect job metadata and the corresponding runtime; never use `ansible-galaxy collection list` from a laptop as proof for a Controller job.

## 10. Creating a Job Template using a Git Project

Once the Project syncs successfully and playbooks appear, you can create a Job Template using a common sequence:

1. Open **Templates** and create a **Job Template**.
2. Give it a scope-clear name, such as `configure-web-staging`.
3. Select the appropriate **Job Type**, typically **Run** to apply changes or **Check** to simulate changes within module capabilities.
4. Select the **Project** synced from Git.
5. Select the **Playbook** from the Project's detected content list, e.g., `playbooks/configure-web.yml`.
6. Select the **Inventory** containing the `web` group and staging hosts.
7. Select an approved **Execution Environment**.
8. Attach the **Machine Credential** and **Vault Credential** if needed by the playbook.
9. Specify **Limit**, **Job Tags**, timeout, or other launch options only when truly required.
10. Save and review the config, then launch against an authorized test scope.

Target Job Template example:

```text
Name:          configure-web-staging
Project:       platform-ansible-config
Playbook:      playbooks/configure-web.yml
Inventory:     staging-linux
Credential:    staging-ssh
Vault:         staging-vault (if used by playbook)
EE:            ansible-ee-approved
Limit:         staging-web-canary
Job Type:      Check / Run in stages
```

**Job Type = Check** does not guarantee zero side effects: some modules lack full check-mode support, tasks marked `check_mode: false`, or special plugin behavior may act unexpectedly. Inspect playbooks and validate on staging before touching production.

### 10.1. A Project URL is not an Inventory

A common mistake is creating a Git Project containing `inventories/staging/hosts.yml` and assuming the Job Template now has that Inventory. Controller requires **an Inventory object** configured or synced independently. One Project can serve multiple Inventories when playbooks are reusable and only environment data varies.

### 10.2. Caution with "Prompt on Launch" and branch overrides

When a Job Template lets launchers freely supply **SCM branch, extra vars, inventory, or credentials**, they can drastically alter job content and scope. Enable only prompts required by the process.

Specifically, **Allow Branch Override** on a Project combined with Job Template branch override options (where supported by version) can allow running unreviewed branch code. Do not enable this with privileged production credentials without strict RBAC and approvals.

## 11. Project sync and the condition of "latest code"

Key concepts to distinguish:

- **Remote branch HEAD:** the latest commit on a branch at the Git server at a given moment.
- **Project SCM revision:** the commit the Project last successfully synced and currently references.
- **Job SCM revision:** the actual commit used or recorded for a specific run.
- **Job Template:** the config invoking a playbook; it does not replace per-Job revision history.

Suppose:

```text
10:00: Git main -> commit A
10:05: Project sync succeeds -> revision A
10:10: Git main -> commit B
10:12: Job runs without Project sync -> may still use A
10:20: Project sync succeeds -> revision B
10:25: Next job -> may use B
```

This illustrates the risk of moving Git branches when Controller uses cached sync state. Whether a job updates before launch depends on **Project settings, cache timeout, how the job requests a ref, and sync status**. Thus, for reproducibility or auditing, read **the job's revision**, not just the branch name `main`.

### 11.1. When Update Revision on Launch is enabled

This option tells the job request to check/update SCM before running per Controller rules. However, **Update Cache Timeout** can allow reusing a recent sync; do not assume every launch runs a fresh `git fetch`.

If a Git update fails, never silently assume the job used new content. Inspect the Project Update, error logs, revision, and Controller orchestration policy, as fail vs. fallback-to-old-cache behavior can vary by flow and version. For controlled environments, pipelines should block deployment when the approved ref cannot be verified.

### 11.2. Never edit files directly inside the Project workspace

Workspaces managed by Controller can be reset by clean, delete/update, or sync operations. Editing playbook files directly inside the workspace as a "quick fix" risks losing changes, leaves no commit for review, and breaks revision traceability.

Always update content in Git via PR or an approved hotfix workflow, tag/commit it, and trigger a Project sync to the exact ref.

## 12. Inspecting Projects and revisions via API

Alongside the UI, many AWX/Controller versions provide a REST API under `/api/v2/`. The API helps inspect metadata to verify running versions; verify exact paths and schemas on your deployed Controller.

*Read-only* example inspecting Project ID `42` with `curl` and `jq` from an authorized admin host:

```bash
# AWX_BASE_URL and AWX_TOKEN are supplied from a secure environment.
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_BASE_URL/api/v2/projects/42/" \
  | jq '{id, name, scm_type, scm_branch, scm_revision, status}'
```

Illustrative logical output:

```json
{
  "id": 42,
  "name": "platform-ansible-config",
  "scm_type": "git",
  "scm_branch": "main",
  "scm_revision": "0123456789abcdef0123456789abcdef01234567",
  "status": "successful"
}
```

IDs and commit hashes are illustrative only. Never store tokens in shell history, URL query strings, or CI logs; use an appropriate credential store.

To inspect a specific job, depending on version there is an endpoint:

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_BASE_URL/api/v2/jobs/1042/" \
  | jq '{id, status, project, inventory, job_template, scm_revision}'
```

Cross-check this data with the run ID, playbook, EE, inventory, credentials (only allowed names/IDs), and Job task events. **Do not treat sample fields as an immutable API contract**: versions may alter fields or visibility permissions.

### 12.1. Triggering a Project Update via API

When sync automation is needed, the REST API typically exposes a Project Update action, for example:

```bash
# This operation requires Project update permission; run only when authorized.
curl -fsS -X POST \
  -H "Authorization: Bearer $AWX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}' \
  "$AWX_BASE_URL/api/v2/projects/42/update/"
```

A POST **has side effects**: it instructs Controller to start a Project Update. The immediate response does not mean the sync finished; poll the related Project Update/job status and confirm the target revision succeeded before deploying.

Never run update API calls against production merely to test syntax. Use lab or staging Projects and limited permissions.

## 13. Recording run evidence for source traceability

A useful deployment record should connect:

```text
Git repository + commit SHA
      |
      v
Project + SCM Update ID
      |
      v
Job Template + Job ID
      |
      +--> Inventory / limit / host scope
      +--> Execution Environment image digest
      +--> Collection/role versions
      +--> Credentials (metadata, no secrets)
      |
      v
Task events / recap / health check
```

Essential metadata:

| Data | Purpose |
| --- | --- |
| Repo URL and **SCM revision** | Know the exact playbook/role content used |
| Project Update status, timestamp | Prove the revision synced and identify errors |
| Job Template / Job ID | Link execution instance to launch config |
| Inventory and `limit` | Identify affected hosts |
| EE image identifier/digest | Know the job's runtime and dependencies |
| Installed collections/roles | Trace external modules and plugins |
| Job result, changed/failed/skipped | Determine which tasks and hosts changed |
| Health/readiness result | Confirm app/host health beyond playbook status |
| Approver / change request | Operational authorization, if required by process |

Evidence **must not** contain tokens, Vault passwords, SSH private keys, full sensitive inventory vars, or secret-bearing diffs. Job event systems can store hostnames, variable names, and internal errors; apply RBAC and retention schedules per policy.

A commit SHA alone only proves Git content; if collections use version ranges or EE tags drift, include actual version manifests and artifact digests.

## 14. Factors causing differences even at the same commit

Suppose two jobs both use Project revision `012345...` yet yield different results. Check:

1. **Inventory/host vars:** staging and production have different config values, or a host belongs to multiple groups with differing variable precedence.
2. **Extra vars/survey:** the job was launched with new data or overrides of defaults.
3. **Credentials/secrets:** Vault, cloud credentials, or secret manager values rotated.
4. **Execution Environment:** the image tag updated or the job used a different EE.
5. **Collections/roles:** requirements used version ranges or resolved to different artifacts.
6. **Package repositories:** `package: state=latest` picked a newer package at run time.
7. **Dynamic inventory:** host lists shifted due to autoscaling.
8. **External API sources:** lookup/plugins fetched fresh data.
9. **Initial host state:** a host drifted, a service stopped, or OS versions differed.
10. **Job tags/limit:** selected tasks and hosts differed from the previous run.

Hence, "re-running the same commit" is only part of testing idempotence. To confirm a zero-change second run, lock down all inputs and verify expected host changes.

## 15. Managing changes and rolling back Project versions

If a new playbook version causes errors, you can revert to a tested commit or tag by updating the permitted ref on the Project/Job Template, syncing, and executing through the approval process.

Example strategy:

| Environment | Source ref in use | Handling on failure |
| --- | --- | --- |
| Development | `develop` | Fix code, review, and re-sync |
| Staging | `release/1.4` or candidate commit | Pin prior commit, retry, and verify health |
| Production | Approved commit/tag | Switch to known-good revision, sync, test, and roll out in batches |

### Controlled rollback steps

1. Identify the failing Job ID and its actual **SCM revision**.
2. Locate a previous revision that succeeded against the same environment or matching test suite.
3. Check the older revision's dependencies: are the EE, collections, roles, and app artifacts still available?
4. Update the ref to the approved commit/tag within permitted scope; sync and verify the revision.
5. Run syntax-check, check/diff, and verify on an appropriate canary/staging target.
6. Roll out in batches and observe health.
7. Record the new Job ID, verification results, and reference to the rollback event.

**Important:** rolling back Ansible code **does not automatically revert machine state or data**. If a playbook migrated a database schema, deleted files, or altered permissions, separate backups and recovery plans are required. If a release adopted a new secret format, running old code may fail due to incompatibility. Never simply switch the branch back and assume the system is safely restored.

### Should production jobs allow branch overrides?

It can help during hotfixes, yet carries high risk if users can enter arbitrary refs. A safer model is typically **a production Job Template bound to an approved ref**, gated by change approval, using a dedicated, audited release/rollback process. Override capabilities should be restricted strictly to necessary roles.

## 16. Scheduled syncs and webhooks

For frequently updated repos, some Controller setups support:

- **Schedule:** sync the Project on a schedule or run Job Templates conditionally.
- **Update on Launch:** request a Project update before running a job.
- **Webhook/integration:** the Git server triggers update/run workflows upon events, depending on Controller features and config.

These three differ in automation level. **Auto-syncing does not mean auto-applying to production.** You can let staging pull new commits rapidly, while production requires tested and approved release tags/commits.

For webhooks, validate the event source, webhook signature/secret, permissions, and accepted branches. Never leave a webhook endpoint open for arbitrary external callers to trigger jobs using sensitive credentials. Do not assume a webhook finished syncing before launching the newly pushed revision unless you enforce orchestration ordering.

## 17. Common errors when connecting Projects to Git

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Project sync reports authentication failed | Private repo URL without proper SCM Credential | Check URL, read permissions, credential type, and secret |
| Git reports host key verification failed | Controller does not trust the SSH host key | Register the right host key; do not globally disable checks |
| Git HTTPS reports certificate verify failed | Internal CA is untrusted | Configure proper CA trust for the Controller environment |
| Sync reports repository/branch not found | Wrong URL or SCM Branch/Tag/Commit | Verify ref exists and Git read access |
| Project sync succeeds but playbooks do not appear | Playbooks are outside Controller-recognized structure or invalid YAML | Check repo layout, YAML files, and playbook list post-sync |
| Job runs an old playbook | Not synced, cache timeout, or job bound to another ref | Compare remote HEAD, Project revision, and Job SCM revision |
| Job reports role not found | Role missing in repo, wrong requirements, or dependency download disabled | Check role name, `roles/requirements.yml`, download settings, and EE |
| Job reports collection module not found | Collection not installed, wrong path, or incompatible | Check `collections/requirements.yml`, Automation Hub, EE, and versions |
| Private dependency auto-download fails | Main repo credential lacks access to dependency sources | Provide separate scoped credentials per policy with read-only rights |
| Two jobs on same ref behave differently | Different EE, inventory/secrets, or unpinned dependencies | Compare job metadata and actual runtime versions |
| SCM override runs unreviewed branch | Allow Branch Override or prompts too permissive | Restrict permissions, allowed refs, and approval workflow |
| Production tag shifts silently | Force-moved tag or lax release control | Protect tags, pin commits, and record revisions in evidence |
| Slow sync or oversized pulls | Large repo, submodules, LFS, caching, or delete-on-update | Trim unnecessary content; review sync settings |
| Secrets appear in Project Update logs | Token embedded in URL or task debugging secrets | Revoke token and move to Credential/secret store |

### Layered troubleshooting method

When a Job fails after a Git update, check in order:

1. **Git:** do the repo/ref exist, and are permissions and TLS/SSH valid?
2. **Project Update:** did the sync succeed, and which revision was checked out?
3. **Dependencies:** which collections/roles were installed, and is Hub/Galaxy reachable?
4. **EE:** does the runtime have matching Ansible Core, Python, and SDK versions?
5. **Job Template:** are playbook, inventory, credentials, limit, and survey/extra vars correct?
6. **Target hosts:** SSH/WinRM connectivity, execution privileges, facts, and real OS state.
7. **Application:** do health/readiness checks pass after Ansible finishes?

Investigating layer by layer is faster than repeatedly clicking Sync or Launch without isolating the failure point.

## 18. Practice exercises on a test Project

**Exercise 1 — Create a sample repository.** Build the structure from section 2, add the `web_config` role, `configure-web.yml` playbook, and a README documenting variables. Run `--syntax-check` from a checkout in an Ansible lab environment.

**Exercise 2 — Link Git.** In an authorized test AWX/Controller, create a Git Project pointing to the lab repo. If private, create a read-only SCM Credential. Sync and record status, revision, and update timestamp.

**Exercise 3 — Observe branch drift.** Make a new commit on the lab branch without syncing. Compare remote HEAD with the Project's current revision. Sync again and note the change. Explain why branch names alone cannot prove a job's revision.

**Exercise 4 — Pin dependencies.** Create `collections/requirements.yml` with a test collection and pinned version. When the system supports Project Update dependency downloads, inspect the result. Otherwise, build an EE containing the dependency and compare version management approaches.

**Exercise 5 — Create a safe Job Template.** Select the Project, playbook, staging Inventory, EE, and test Machine Credential. Limit to one lab host, use Job Type Check where appropriate, then run for real after approval.

**Exercise 6 — Compare Job A and B.** Run two jobs at the same commit while modifying a non-sensitive variable in the staging inventory. Record revision, EE, changed variable, and changed/health results to see the distinction between source code and job inputs.

**Exercise 7 — Investigate missing role/module.** Deliberately reference a collection absent from the lab EE/dependencies. Observe the error, locate the root cause across Project requirements, Hub source, EE, or role path, and fix it via supported mechanisms.

**Exercise 8 — Simulate rollback.** Push two lab commits; simulate the second failing post-checks. Select the known-good revision again, sync, verify the Job revision, and run health tests. Explain the limits of rollback regarding host state and data.

### Self-assessment questions

1. How do a Project and a Job Template differ?
2. Does a successful Project sync mean the playbook has run on target hosts?
3. How do Git branches, release tags, and commit SHAs differ in reproducibility?
4. Why can a job pointing to `main` still run an older revision if not synced?
5. How can Update Revision on Launch and Update Cache Timeout affect which content is used?
6. How do the responsibilities of an SCM Credential differ from Machine and Vault Credentials?
7. Which dependencies are managed by `collections/requirements.yml`, `roles/requirements.yml`, and the EE image?
8. Why can two jobs with the same Project revision produce different outcomes?
9. What risks does Allow Branch Override introduce if combined with production privileges?
10. When rolling back Git to an older commit, what is not automatically restored on hosts?

## Key takeaways

- **A Project is the source of Ansible content**, while **a Job Template binds that content to an inventory, EE, credentials, and execution parameters**.
- **A Git ref is only a source selector**; for traceability, inspect the actual **Project SCM revision** and **Job SCM revision**.
- **Branches move**; production should favor protected tags or approved commits rather than equating "latest" with "tested."
- **Collections, roles, and Execution Environments** follow independent version lifecycles; pinning a Git commit is not enough to reproduce the entire runtime.
- **RBAC, scoped credentials, Git reviews, and secret-free logs** are essential safeguards when connecting Controller to repositories.
- **Sync, test, launch, health checks, and rollback** must be controlled steps; reverting code does not guarantee restoring all host states or data.
