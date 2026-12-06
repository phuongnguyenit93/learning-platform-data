# Creating Job Templates with Playbooks and Execution Environments

> **Chapter:** AWX and Controller  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible: inventories, connectivity, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, checking changes, and operating many machines consistently.

## 1. Scenario: turning a playbook into an executable, controlled job

A DevOps team already has a repository containing Linux configuration playbooks and an application deployment role. On the author's laptop, `ansible-playbook -i inventory ...` succeeds. However, when multiple people operate together, the team needs answers to these questions:

- Who is allowed to run playbooks, on which machines, using which accounts?
- Is the operator using the right source code revision, collections, and Python libraries?
- How are SSH/WinRM credentials and Vault passwords provided without leaking into Git?
- Can we test on a canary host, review logs, and verify before expanding?
- Is job history preserved to investigate failures or repeat a deployment?

**AWX** is the Ansible orchestration project with a web UI and API; **Red Hat Ansible Automation Controller** is the commercial controller component in Ansible Automation Platform. Versions and UI labels may vary, yet both apply the model **Project → Inventory → Credentials + Execution Environment → Job Template → Job**.

A **Job Template** declares *how to run a playbook*: which project, which inventory, which playbook, which execution environment (EE), which credentials, and which runtime options. Every time someone clicks **Launch**, the controller creates a specific **Job** with its own status, logs, timestamps, and outcome.

> **Key takeaway:** A Job Template is neither the playbook itself nor a container image. It **binds** automation code to an execution environment, host list, and access credentials so authorized users can run jobs consistently.

### Learning objectives

After this lesson, you can:

1. Distinguish Organization, Project, Inventory, Credential, Execution Environment, Job Template, and Job.
2. Prepare a playbook in source control and an EE image containing required dependencies.
3. Create a Job Template in the AWX/Controller UI, selecting the right Project, Inventory, Playbook, and EE.
4. Attach Machine Credentials, Vault Credentials, or cloud credentials for their exact intended roles.
5. Run read-only tests, apply host/canary limits, and use check mode for state-changing tasks.
6. Read Job results, identify the SCM revision, targeted hosts, `changed` states, and failure causes.
7. Manage RBAC, input variables, prompt-on-launch, logs, and least privilege.
8. Understand how to manage Job Templates declaratively via the `awx.awx` collection as scale grows.

## 2. Understanding AWX/Controller objects before creating a Template

~~~mermaid
flowchart TD
    ORG["Organization / Team / RBAC"] --> PROJECT["Project\nGit repository + SCM revision"]
    ORG --> INVENTORY["Inventory\nHosts, groups, sources"]
    ORG --> CREDS["Credentials\nMachine, Vault, cloud, SCM"]
    IMAGE["Execution Environment\nContainer image + dependencies"] --> JT["Job Template"]
    PROJECT --> JT
    INVENTORY --> JT
    CREDS --> JT
    JT -->|"Launch"| JOB["Specific Job\nStatus + Job Events + logs"]
    JOB --> HOSTS["Managed nodes / cloud APIs"]
~~~

| Object | Primary role | Example |
|---|---|---|
| **Organization** | Partition ownership and access grants in the controller | `Platform Engineering` |
| **Project** | Link Ansible code to an SCM repository or allowed project source | `infra-config` from Git |
| **Inventory** | Collection of hosts, groups, inventory vars, or dynamic inventory sources | `Linux Lab` |
| **Credential** | Provide identity/auth channel for SCM, hosts, Vault, or cloud | `Linux Lab SSH`, `Lab Vault` |
| **Execution Environment (EE)** | Container image containing Ansible, collections, Python SDKs, and control utilities | `platform-ee-linux:1.0` |
| **Job Template** | Reusable configuration invoking a playbook with the objects above | `Verify Linux - Lab` |
| **Job** | One specific execution of a Job Template | Job ID, status, output, timestamps |
| **Schedule / Workflow** | Schedule runs or coordinate multiple jobs and conditions | Periodic checks, approval then deploy |

**One-to-many relationships:** One Project can hold many playbooks; one EE serves many Job Templates; one Job Template can be Launched many times to spawn many Jobs. You do not need to duplicate repositories for every host.

### 2.1. Project differs from Inventory

**Project** answers: "Where do playbooks/roles come from?". **Inventory** answers: "Which hosts do we run against?". In AWX, an Inventory can be entered manually or synced from a dynamic source; do not assume every inventory file in Git automatically becomes an AWX Inventory object.

For instance, a playbook declares `hosts: linux_lab`, yet the Inventory selected on the Job Template lacks group `linux_lab`. Controller will report "no hosts matched" even though the Git Project and EE are valid. Therefore verify both **the group name in the playbook** and **the hosts present in the job's actual inventory**.

### 2.2. When do Project, Job Template, and Job differ?

- **Project:** represents SCM-synced source code, tracking sync runs/statuses and revisions.
- **Job Template:** stores the chosen playbook, inventory, EE, credentials, and settings for future runs.
- **Job:** is the snapshot of the effective config and execution outcome of one specific run. A Job can succeed or fail without modifying the Job Template definition.

Always inspect **the Job's SCM revision**, not just the Project's branch name, to know which code a job actually executed.

## 3. End-to-end example: checking Linux hosts before configuring

Suppose the team wants to build Job Template **Verify Linux - Lab** to verify SSH connectivity to Linux hosts, and then build a separate template for configuration changes.

Example repository:

~~~text
infra-config/
├── playbooks/
│   ├── verify-linux.yml
│   └── prepare-app-dir.yml
├── roles/
│   └── app_config/
│       ├── defaults/
│       └── tasks/
└── collections/
    └── requirements.yml
~~~

This repository is synced as **Project `infra-config`** in AWX. The two playbooks sit relative to the Project root: `playbooks/verify-linux.yml` and `playbooks/prepare-app-dir.yml`.

### 3.1. Read-only verification playbook

~~~yaml
# playbooks/verify-linux.yml
---
- name: Verify Linux hosts in lab
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Verify Ansible can execute modules on host
      ansible.builtin.ping:

    - name: Read identity executing the task
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: remote_user
      changed_when: false

    - name: Display non-sensitive check information
      ansible.builtin.debug:
        msg:
          - "Inventory host: {{ inventory_hostname }}"
          - "Executing user: {{ remote_user.stdout }}"
~~~

`ansible.builtin.ping` **is not ICMP ping**; it verifies Ansible can connect and execute a module on the Linux host, usually requiring a compatible Python on the managed node. The `id -un` task is read-only, so `changed_when: false` is set.

This test installs no packages, writes no files, and starts no services. It is ideal as a **first Job Template** because it isolates connectivity/credential errors from application config errors.

### 3.2. A configuration-changing playbook for a later stage

~~~yaml
# playbooks/prepare-app-dir.yml
---
- name: Create application directory with control
  hosts: linux_lab
  gather_facts: false
  become: true

  tasks:
    - name: Ensure application directory exists
      ansible.builtin.file:
        path: /opt/demo-app
        state: directory
        owner: root
        group: root
        mode: "0755"
~~~

This is an idempotent declarative task example: the first run may create the directory; subsequent runs in the same state should require no changes. It **modifies target machines**, so run it only after verifying the host group, privilege escalation, and approval process.

**Do not cram two playbooks behind a single Launch button.** A standard Job Template selects **one playbook**. Create a separate template for `prepare-app-dir.yml`, or use a Workflow Job Template to coordinate multiple templates.

### 3.3. Corresponding Inventory

In AWX, the administrator creates Inventory `Linux Lab` and group `linux_lab` with these hosts:

~~~yaml
# Illustrative equivalent inventory content
all:
  children:
    linux_lab:
      hosts:
        lab-web-01.example.net:
        lab-web-02.example.net:
~~~

Hostnames are illustrative. If using dynamic inventory, sync the inventory source first and inspect generated hosts. Never use a production Inventory for lab exercises.

Group `linux_lab` in the Inventory must match `hosts: linux_lab` in both playbooks. When a user selects `Limit: lab-web-01.example.net`, the job runs only on the intersection of the playbook host pattern, selected Inventory, and applied Limit.

## 4. Preparing a reproducible Execution Environment

### 4.1. What is an EE in a Job Template?

An EE is **the container image used to run Ansible**. It typically includes:

- `ansible-core` / Ansible Runner compatible with the controller.
- Collections required by playbooks and connection/inventory plugins.
- Python packages like `boto3`, `pywinrm`, or `jmespath` when modules need them.
- OS packages and tools such as an SSH client, Git, or system libraries.

**The EE is not a container running `demo-app`** on target hosts. Controller uses the EE to orchestrate tasks. Remote Linux tasks still require managed-node prerequisites such as a Python interpreter and filesystem permissions.

When using cloud module `amazon.aws.ec2_instance_info` with `hosts: localhost`, the AWS SDK generally needs to be in the EE. When using WinRM to manage Windows, `pywinrm` belongs in the EE while the PowerShell/WinRM endpoint lives on the Windows host.

### 4.2. Choosing a tested image

Suppose the Platform team published an image:

~~~text
registry.example.net/automation/platform-linux-ee:1.0
~~~

This is only an **illustrative image name**, not a publicly reachable registry. In real environments, prefer images from trusted, governed registries that undergo vulnerability scanning and compatibility testing. Ideally, store and reference images by **immutable digest**:

~~~text
registry.example.net/automation/platform-linux-ee@sha256:<DIGEST_THAT_WAS_VERIFIED>
~~~

The bracketed part is a placeholder, **not a valid digest to copy and run**. Tag `:1.0` can be overwritten; a digest identifies the exact published image content. Match the platform/architecture to the execution nodes running the job.

### 4.3. Building a custom EE with Ansible Builder

Reference definition using Builder v3 schema:

~~~yaml
# execution-environment.yml (EE build source, not a Job Template)
---
version: 3

images:
  base_image:
    name: registry.example.net/automation/base-ee:approved

dependencies:
  galaxy: collections/requirements.yml
  python:
    - jmespath

# Versions of ansible-core, runner, Python, and OS packages
# must be properly locked by the base image or team definition.
~~~

The internal base image in the example must exist and provide a compatible environment; this snippet is not a complete production recipe. Lock Ansible, Python, collection, SDK, and base image versions, then verify with smoke tests. With Builder v3, a sample build command is:

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/platform-linux-ee:test \
  --container-runtime podman
~~~

After testing the image, authorized personnel push it to the registry and configure the controller to use the published image. **Job Templates do not rebuild the EE** from `execution-environment.yml` on each run.

### 4.4. Verifying before registering the EE

Minimal check on a host permitted to run containers:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/platform-linux-ee:test \
  -c 'ansible --version && ansible-galaxy collection list'
~~~

For images targeting AWS/Windows, add import checks for SDKs and FQCN module documentation. Never install libraries manually inside a running container and assume the image is fixed: the next job creates a fresh container and loses the change. Edit the **definition**, rebuild, test, and publish a new digest.

## 5. Preparing Controller objects in order

A practical order to prevent missing references when creating a Job Template:

~~~mermaid
flowchart TD
    A["Organization and RBAC"] --> B["Execution Environment: image registry"]
    B --> C["Source control credential (if private repo)"]
    C --> D["Project: SCM + update"]
    D --> E["Inventory + groups + hosts"]
    E --> F["Machine/Vault/Cloud Credentials"]
    F --> G["Job Template: choose project/playbook/inventory/EE"]
    G --> H["Launch read-only on canary"]
    H --> I["Review, expand, or create separate change template"]
~~~

In the AWX/Automation Controller UI, menus and layouts vary by version. Common sections are **Resources / Projects / Inventories / Credentials / Templates / Execution Environments**. Look for the corresponding function rather than relying strictly on one UI version's menu label.

### 5.1. Organization and creator permissions

Suppose Organization `Platform Engineering` exists. The administrator grants rights to manage Projects, Inventories, Credentials, EEs, and Job Templates to appropriate groups. Someone permitted only to **Launch** jobs does not automatically have rights to edit templates, read secrets, or attach new credentials.

Before creating a Template, clarify:

- Who owns the Project and reviews playbook code?
- Who manages the Inventory and the list of modifiable hosts?
- Who provisions/revokes Machine and Vault credentials?
- Who can edit Job Templates, who can only launch, and who can view results?
- Which resources belong to lab, staging, and production?

Separate organizations/teams and roles by function so not every member can modify production templates or launch jobs with broad credentials.

### 5.2. Registering an Execution Environment

Under **Execution Environments**, create a new EE entry:

| Property | Illustrative value |
|---|---|
| **Name** | `platform-linux-ee-1.0` |
| **Image** | `registry.example.net/automation/platform-linux-ee:1.0` or verified digest |
| **Organization** | `Platform Engineering` if controller supports scoping |
| **Pull policy** | Per approved registry/cache strategy |
| **Registry credential** | Credential solely for pulling private images, if needed |

**Registry credentials differ from Machine credentials.** A credential allowing execution nodes to pull container images does not grant SSH access to Linux hosts. If a node fails to pull the image due to TLS, DNS, or authentication, the job can fail **before the playbook starts**.

Select the EE explicitly on the Job Template when the team wants dependencies clearly declared. Some controllers inherit a default EE at the organization, Project, or global level; inheritance is convenient, yet you must verify **the job's effective EE** to ensure reproducibility.

### 5.3. Creating a Project from a Git repository

Under **Projects**, create:

~~~text
Name:           infra-config
Organization:   Platform Engineering
Source Control: Git
Source URL:     https://git.example.net/platform/infra-config.git
SCM Credential: <only if repo requires auth>
Branch/Tag:     <governed release or branch>
~~~

These are illustrative values. Upon saving, **Sync** the Project and verify update status before creating the Template. Controller must be able to read `playbooks/verify-linux.yml` at the synced revision.

A failed Project Sync may stem from a wrong repository URL, insufficient Git credential permissions, untrusted TLS CA, nonexistent branch, or failed dependency download. Never work around this by putting Git SSH private keys directly inside the repository.

**Reproducibility:** if a Project always pulls the tip of `main` on every Launch, consecutive runs of the same Job Template can execute different commits. For critical environments, use a protected release/branch or tag workflow, record the **SCM revision in Job Details**, and configure appropriate Project update policies.

### 5.4. Creating an Inventory and host group

Under **Inventories**, create `Linux Lab` in the target organization. Create group `linux_lab` and the two illustrative hosts. If using a dynamic inventory source, Sync first and inspect actual hosts.

For `hosts: linux_lab`, if the group is empty or missing, the Job has zero hosts to target. This differs from SSH failures: on a host-matching miss, the playbook never even attempts to reach any managed node.

Avoid storing plaintext `ansible_password` in inventory variables; place authentication data in Credentials. Non-sensitive variables like `ansible_python_interpreter`, `app_env`, or service ports can live in group/host vars when needed while respecting variable precedence.

### 5.5. Creating a Machine Credential

Under **Credentials**, create a **Machine** credential for lab Linux hosts:

~~~text
Name:        Linux Lab SSH
Type:        Machine
Username:    automation
SSH key:     <entered via controller secret field>
Privilege escalation: configure only if tasks actually need it
~~~

The SSH private key, passphrase, and optional become password are stored in the controller's credential store; never place them in `verify-linux.yml` or plaintext `group_vars`.

Read-only tasks like `ansible.builtin.ping` do not require `become`. Playbook `prepare-app-dir.yml` uses `become: true`, so it requires an authorized user with matching sudo privileges on managed nodes.

### 5.6. Adding Vault or cloud credentials when needed

If the Project contains Ansible Vault-encrypted files, create a **Vault Credential** matching the Vault ID and password source. Controller supplies the password so Ansible decrypts Vault files during the Job; the Vault password **differs from** the SSH password or application secrets inside the Vault file.

If the playbook calls AWS APIs, use a cloud credential/workload identity supported by the controller and scope down the IAM role. Never attach cloud Administrator credentials to a Job Template that only checks SSH.

**Not every Job Template needs multiple credentials.** The `verify-linux.yml` test needs only the Machine Credential, unless the inventory or project has special authentication requirements.

## 6. Creating the Job Template in the AWX/Controller UI

Once the Project has Synced, Inventory has hosts, EE is accessible, and Credentials are ready, go to **Templates → Add → Job Template** (exact action names depend on UI version). Fill in fields as follows:

| Job Template field | Illustrative value | Purpose |
|---|---|---|
| **Name** | `Verify Linux - Lab` | Clear name stating environment and task |
| **Job Type** | `Run` | Execute read-only verification playbook |
| **Organization** | `Platform Engineering` if field shown | Administrative scope |
| **Inventory** | `Linux Lab` | Eligible target host list |
| **Project** | `infra-config` | Git playbook source |
| **Playbook** | `playbooks/verify-linux.yml` | Specific playbook inside Project |
| **Execution Environment** | `platform-linux-ee-1.0` | Tested Ansible image |
| **Credentials** | `Linux Lab SSH` | Auth to Linux hosts |
| **Limit** | `lab-web-01.example.net` | Run on one canary first |
| **Verbosity** | `0` or `1` when testing | Limit output volume and sensitive log exposure |
| **Job Tags / Skip Tags** | Leave blank here | Filter tasks only when playbooks define clear tags |
| **Extra Variables** | Not needed for `verify-linux.yml` | Add only variables with an explicit contract |
| **Timeout / Forks** | Per lab policy | Bound runtime and parallelism |

On controllers without a direct Organization field on the Job Template form, organization membership is inferred from the Project/Inventory or system policy. Field names and ordering vary by version; the principle is **the Job must bind the right Project, Inventory, Playbook, EE, and Credentials**.

### 6.1. What does a single Launch actually target?

Suppose three host selection layers exist:

~~~text
Playbook hosts:        linux_lab
Inventory Linux Lab:   lab-web-01, lab-web-02
Template Limit:        lab-web-01

Result: only lab-web-01 is targeted for execution.
~~~

`Limit` narrows selected hosts **within the inventory and playbook scope**; it does not grant host permissions or allow tasks to run outside the inventory. For production, set explicit Limits and require approval before expanding.

### 6.2. Job Type: Run vs. Check

- **Run:** executes the playbook normally; tasks can modify systems if modules and permissions allow.
- **Check:** asks Ansible to simulate changes in check mode. Modules lacking full check-mode support may skip or yield results differing from a real run.

A Job Template can use `Job Type: Check` for a preview stage; after review, provide a clean operational path to run for real—such as a dedicated `Run` Template or changing Job Type via an authorized process.

**Job Type Check does not replace safe canary testing.** Modules still connect and read data from hosts or cloud APIs; logs may still contain sensitive details. If enabling diff or high verbosity, audit secret sources and `no_log`.

### 6.3. Prompt on Launch and Surveys

Several fields can allow **Prompt on Launch**: Inventory, Credentials, Limit, Extra Variables, Tags, or Job Type depending on features and version. Avoid enabling all of them, as that changes the Job Template's contract on every run.

For example, when allowing operators to pick an environment:

~~~yaml
# Illustrative Extra Variables for a playbook supporting them
app_environment: staging
app_release: "2026.12.01"
~~~

In `verify-linux.yml`, those variables are **not yet used**. Never add variables purely to decorate the UI. When using a Survey, define questions, types, choices, required flags, and safe defaults; re-validate inside the playbook/role with `assert` whenever possible.

**Prompt security:** Extra Vars have very high precedence in Ansible and can override inventory/role variables. Restrict who can supply Extra Vars, and prevent arbitrary overrides of dangerous variables like deletion paths, production endpoints, or admin users. Review Launch user roles/permissions and design strict input contracts.

### 6.4. Tags, forks, and concurrency

`Job Tags`/`Skip Tags` are meaningful only when tasks/roles are intentionally tagged. Entering arbitrary tags on untagged playbooks can cause the Job to run fewer tasks or none at all.

`Forks` controls how many hosts Ansible processes in parallel; excessive values can strain SSH, APIs, or target services. Some controllers also support concurrent jobs, instance groups, or job slicing; these are advanced controls governed by execution node capacity and resource/permission limits. Never crank up concurrency to work around connection failures.

## 7. Testing the Job Template iteratively

### 7.1. First round: read-only on a canary

Steps:

1. Verify Project Sync succeeded with the right Git source/branch/revision.
2. Verify Inventory contains group `linux_lab` and `lab-web-01.example.net`.
3. Verify Machine Credential `Linux Lab SSH` belongs to lab.
4. Verify Job Template points to the right EE and Playbook `verify-linux.yml`.
5. Click **Launch**, supply Limit/prompted variables if enabled, and confirm scope.
6. Open the new Job in the Jobs list to inspect status and stdout/events.

Expected output on canary:

~~~text
TASK [Verify Ansible can execute modules on host] *******
ok: [lab-web-01.example.net]

TASK [Read identity executing the task] *****************
ok: [lab-web-01.example.net]

PLAY RECAP **********************************************
lab-web-01.example.net : ok=3 changed=0 unreachable=0 failed=0
~~~

Exact `ok` counts vary by version, callback, and task counting. What matters is **the right host was targeted, connectivity worked, read-only tasks caused zero changes, and the Job finished successfully**.

### 7.2. Second round: previewing a state-changing playbook

Create a second Job Template, e.g., `Prepare App Directory - Lab`:

~~~text
Project:                infra-config
Inventory:              Linux Lab
Playbook:               playbooks/prepare-app-dir.yml
Execution Environment:  platform-linux-ee-1.0
Credentials:            Linux Lab SSH
Job Type:               Check
Limit:                  lab-web-01.example.net
~~~

Run in **check mode** to see whether Ansible plans to create `/opt/demo-app`. If the UI allows enabling Diff and security policy permits, inspect the predicted diff; never enable Diff on data holding passwords, tokens, or private keys.

After review, use the **Run** template per approved change workflow. The first real run may report `changed=1`. Running again with identical inputs, absent drift, should report `ok` on the `file` task with zero changes. This tests idempotence in the lab scope.

### 7.3. Expanding to additional hosts

Only after canary passes:

- Verify the second host shares OS/connectivity prerequisites.
- Keep the exact Project revision, EE image digest, and credentials.
- Expand Limit step by step or use a Workflow/Template with playbook `serial` when needed.
- Monitor task failures and application health, not just recap counts.
- Never select the production Inventory merely because the lab job succeeded.

If a playbook modifies services, include dedicated health checks and rollback/forward-fix plans. A successful Job does not prove the application satisfies business requirements.

## 8. Reading Job results and tracing a run

A Job typically provides these fields for auditing:

| Information | Question answered |
|---|---|
| **Status** | Pending, Waiting, Running, Successful, Failed, Canceled, or equivalent state |
| **Started / Finished** | When did the job run and how long did it take? |
| **Launched by** | Which user, schedule, or workflow triggered it? |
| **Job Template** | Which template was executed? |
| **Project / SCM Revision** | Which commit supplied the executed playbook? |
| **Inventory / Limit** | Which host group and which hosts were actually targeted? |
| **Execution Environment** | Which image and version/digest took effect? |
| **Credentials** | Which credential types were attached (without revealing secrets) |
| **Extra Variables** | Which input values were passed (guard sensitive data)? |
| **Job Events / stdout** | Which tasks were ok, changed, skipped, failed, unreachable, and why? |

### 8.1. Common statuses

- **Pending / Waiting:** job has not started yet; may be waiting on execution capacity, dependencies, or orchestration gates.
- **Running:** Ansible is executing tasks.
- **Successful:** execution completed without errors causing Job failure under current settings.
- **Failed:** a task or orchestration step failed.
- **Canceled:** stopped by a user or management mechanism.

A Job marked `Successful` after running zero tasks due to a host-pattern mismatch has not achieved the operational goal. Always inspect **Host Summary** and actually executed tasks, not just the green badge.

### 8.2. Sensitive log data

Sensitive variables can leak via `ansible.builtin.debug`, module error messages, command stdout, or `--diff`. On tasks handling secrets, set `no_log: true` appropriately; also restrict permissions to view Job output, log retention, and access scope.

Do not grant users read access to all production logs if they are unauthorized to see sensitive data. `no_log` reduces task result exposure, yet does not replace proper secret handling across pipeline contents, callbacks, temp files, history, and log aggregators.

## 9. Creating Job Templates declaratively with the `awx.awx` collection

When an organization manages many templates, configuring everything manually in the GUI breeds environment drift. The `awx.awx` collection provides modules to manage AWX/Controller objects via API, including `awx.awx.job_template`.

**Declarative code example** (run from an admin context authorized to manage the controller, not an anonymous self-elevating job):

~~~yaml
# playbooks/manage-controller-template.yml
---
- name: Ensure lab Job Template exists
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Create or update Linux check Template
      awx.awx.job_template:
        name: "Verify Linux - Lab"
        organization: "Platform Engineering"
        project: "infra-config"
        inventory: "Linux Lab"
        playbook: "playbooks/verify-linux.yml"
        job_type: run
        execution_environment: "platform-linux-ee-1.0"
        credentials:
          - "Linux Lab SSH"
        state: present
~~~

**Prerequisites:** the `awx.awx` collection and required Python client/dependencies must exist in the runtime executing the management playbook. The controller endpoint and API token/credential must be supplied via collection-supported mechanisms (such as controller config/environment variables or a credential manager); **never hardcode tokens in YAML**. Before use, inspect parameters via `ansible-doc awx.awx.job_template` for your exact collection version.

This module brings Job Template config into code review and idempotence workflows. However, **it does not auto-create** the Project, Inventory, EE, or Machine Credential if they do not exist yet. Declare prerequisite objects in prior steps with clear ordering and creation permissions.

### 9.1. Avoid running self-management templates with overly broad rights

If using a Job Template to manage the controller itself, govern:

- An API identity permitted to administer **only the necessary objects**.
- The list of organizations/template names the code may edit.
- Who can modify source code and Launch the job.
- Restrictions on locking/editing credentials and production job permissions.
- Testing, review, history, and recovery plans for changes.

An account able to edit production Templates and attach powerful credentials carries huge blast radius. Controller access control must be treated as part of infrastructure security, not merely a UI setting.

## 10. Security model: RBAC, credentials, and input constraints

**Job Templates standardize choices, yet security still depends on surrounding permissions.**

### 10.1. Separation of duties

| Role | Allowed to do | Should not do by default |
|---|---|---|
| **Platform admin** | Manage EEs, registries, organizations, and permissions | Should not routinely use production credentials for every job |
| **Project maintainer** | Review/sync automation source per policy | Should not arbitrarily alter production inventories/credentials |
| **Inventory owner** | Manage host groups and inventory sources | Should not edit playbooks by default |
| **Credential owner** | Provision/revoke credentials for intended scopes | Must not put secrets in Git or job output |
| **Job operator** | Launch and monitor authorized templates | Must not swap EE, Project, credentials, Limit, or Extra Vars outside allowed scope |
| **Auditor** | Inspect history, statuses, and permitted metadata | Must not view plaintext secrets by default |

**Launch/Execute permissions must be scoped per environment.** Avoid designing one generic template that allows swapping Inventory, Credentials, and Extra Vars freely so lab-only operators could switch targets to production.

### 10.2. Protecting secrets at the right layer

| Secret / input | Where should it live? | Note |
|---|---|---|
| Git private repo credential | SCM credential | Used solely for Project Sync |
| SSH key or host login password | Machine Credential | Never store in playbooks |
| Password unlocking Ansible Vault | Vault Credential | Distinct from secrets stored inside Vault |
| Cloud tokens | Cloud credential / workload identity | Scope IAM/RBAC per job |
| Registry token | Registry credential | Only for pulling EE images |
| Regular config variables | Inventory vars / controlled Extra Vars | Validate types and values |
| Sensitive application data | Vault or secret manager | Keep out of stdout/diffs |

Enable `Survey` prompts for operator inputs when needed, but avoid treating it as an uncontrolled secret channel. For sensitive or risky parameters, enforce validation, allowlists, environment constraints, and dedicated reviews.

### 10.3. Controlling source and EE changes

**Reproducing a Job requires at least two identifiers:** the Project's SCM revision and the EE's image digest. A Git branch or `:latest` image tag can shift independently, causing one Job Template to behave differently over time.

For production, establish policies for bumping revisions, upgrading collection versions, updating Python SDKs, and rotating EE images. After changes, run smoke tests in lab and then a production canary before expanding.

## 11. Common troubleshooting when creating and running Job Templates

| Symptom | Possible cause | Check / resolution |
|---|---|---|
| Playbook missing from dropdown | Project not Synced, invalid YAML playbook, or wrong relative path | Sync Project, inspect repo revision and relative paths |
| Project Sync fails | Bad Git URL/branch, missing SCM credential, or network/TLS issue | Check Project Update output and repository permissions |
| Cannot select Inventory | Missing permissions or Inventory sits in another organization | Check Organization/RBAC and object grants |
| Job targets zero hosts | `hosts` pattern mismatches group or Limit too narrow | Inspect Inventory hosts/groups and Host Summary |
| Job fails with `UNREACHABLE` | Wrong SSH/WinRM credential, DNS, firewall, host key, or connection vars | Run read-only canary and inspect connection error |
| Job fails before playbook starts | EE image pull failed, execution capacity, registry, or runtime error | Inspect Job Details, execution node, registry credential, and first events |
| `couldn't resolve module/action` | Collection missing in EE or wrong FQCN | Check collections inside the EE image the Job actually used |
| `ModuleNotFoundError` | Missing Python package in EE or on managed node | Identify where module executes; add dependency in the right place |
| `sudo/become password is required` | Task requires elevation; credential lacks password or sudo policy blocks it | Check Machine Credential and user sudo rights on host |
| `Failed to decrypt` Vault | Missing Vault Credential, wrong password/Vault ID | Cross-check Vault file, credential, and ID label |
| Job Successful yet expected config missing | Tasks skipped, check mode, tag filter, or no hosts matched | Read Job Events, Job Type, tags/limit, and run real Verify |
| Check Job passes yet Run fails | Module lacks full simulation or runtime prerequisites missing | Test on canary, inspect check-mode docs and host state |
| Identical Template yields different Job results | Project Sync revision, EE tag, inventory, or credentials changed | Compare SCM revision, EE digest, and inputs of each Job |
| Job stays pending for a long time | Insufficient capacity, instance group/queue, or unready dependencies | Check execution node status and controller orchestration |
| Output leaks configuration contents | Debug/diff/verbosity or unprotected secret task | Fix task with `no_log`, limit logs and history view rights |

### 11.1. Pre–during–post Job diagnostic flow

~~~mermaid
flowchart TD
    A["Launch Job Template"] --> B{"Project has playbook at right revision?"}
    B -->|No| P["Inspect SCM Project Sync"]
    B -->|Yes| C{"EE image pulls and runs?"}
    C -->|No| E["Inspect registry/EE/execution node"]
    C -->|Yes| D{"Inventory resolves hosts?"}
    D -->|No| I["Inspect groups, hosts, and Limit"]
    D -->|Yes| F{"Connection and auth succeed?"}
    F -->|No| K["SSH/WinRM, credentials, network"]
    F -->|Yes| G{"Playbook runs cleanly and Verify PASS?"}
    G -->|No| T["Module/vars/permissions/check mode"]
    G -->|Yes| H["Record revision, image, and results"]
~~~

Following this flow prevents fixing the wrong layer: do not loosen SSH privileges when the image lacks a Python SDK; do not rebuild the EE when the Inventory group name is wrong.

## 12. Pre-deployment verification checklist

### Checklist when creating a Job Template

- [ ] Project Synced cleanly and playbook exists at the selected path.
- [ ] Inventory contains the right `linux_lab` group and lab hosts, not production by mistake.
- [ ] EE image contains matching Ansible, collections, and SDKs and is pullable from execution nodes.
- [ ] Machine Credential provides the right user/privileges for lab hosts.
- [ ] Vault/SCM/registry/cloud credentials are separated, with zero secrets in Git.
- [ ] Job Template selects the right Project, Playbook, Inventory, EE, and Job Type.
- [ ] Default Limit targets only a single canary for the first test run.
- [ ] Prompt on Launch/Surveys expose only truly required fields and validate inputs.
- [ ] RBAC restricts who edits templates, who Launches, and who views output.
- [ ] Someone is assigned to review Job Events and verify post-run state.

### Checklist when a Job finishes

- [ ] Status succeeded and expected hosts **actually executed tasks**.
- [ ] No unexpected `failed`, `unreachable`, `skipped`, or `changed` counts.
- [ ] SCM revision, EE image, and input settings recorded for reproducibility.
- [ ] No passwords or tokens leaked in stdout/Job Events.
- [ ] For state-changing playbooks, verified host or application state with evidence.
- [ ] For canary runs, made an explicit decision before expanding to more hosts.
- [ ] On errors, categorized cleanly across Project/EE/Inventory/Connection/Task layers.

## 13. Hands-on exercise: creating a template from scratch to successful run

**Context:** The Platform team has two Linux lab hosts in group `linux_lab`. Repository `infra-config` holds `playbooks/verify-linux.yml` and `playbooks/prepare-app-dir.yml`. Controller has a Platform-tested EE image and a Machine Credential scoped solely to those two lab hosts.

**Practice tasks:**

1. Diagram the objects Project, Inventory, Machine Credential, EE, Job Template, and Job, showing how they link together.
2. Create Project `infra-config` from the Git repository and verify playbooks synced accurately.
3. Create Inventory `Linux Lab`, group `linux_lab`, and two lab hosts; verify the playbook targets them.
4. Register EE `platform-linux-ee-1.0`, inspect registry credential requirements for private images, and explain why digests should be recorded.
5. Create Machine Credential `Linux Lab SSH` for user `automation`; do not place the SSH key in the repository.
6. Create Job Template `Verify Linux - Lab` with `Job Type: Run`, playbook `verify-linux.yml`, and Limit set to one host.
7. Launch the job, locate status, SCM revision, Inventory, EE, and stdout in Job Details; confirm `changed=0`.
8. Intentionally target group `does_not_exist` in a separate test playbook and observe the "no hosts matched" output. Explain why you should not blame SSH.
9. Create a second Template `Prepare App Directory - Lab` with `Job Type: Check` and canary Limit; explain check-mode limits before switching to Run.
10. Design a Survey permitting only `lab`/`staging` via an allowlist; explain how to prevent Extra Vars from arbitrarily choosing production.
11. List RBAC requirements if a Helpdesk group may Launch the verification Template yet cannot edit Inventory or view secrets.
12. Write a playbook using `awx.awx.job_template` to ensure the test Template exists; describe how to pass API credentials without committing tokens.
13. Suppose a job passed last week yet fails today with a missing module: outline how to check Project revision, EE digest, collections, and Python dependencies.

### Self-check questions

- How does a Job Template differ from a Job?
- Why does a successful Project Sync not guarantee the playbook will connect to managed nodes?
- What happens if `hosts: linux_lab` does not exist in the selected Inventory?
- Why does an image-pull registry credential not substitute for a Machine Credential?
- Does an EE automatically supply Vault passwords or SSH keys to a job?
- Why can `Job Type: Check` not completely replace canary testing?
- What differs between narrowing hosts with `Limit` and restricting SSH/IAM account permissions?
- When a Job reports Successful, what additional details must you read to confirm the objective was met?
- Why are SCM revision and EE digest important for a reproducible deployment?

**Pass criteria:** The learner creates a Job Template with properly linked objects, runs `verify-linux.yml` successfully on a lab host, reads execution logs and configuration details, isolates error layers, and separates read-only verification from state-changing tasks.

## 14. Conclusion

**A Job Template is the operational interface for a playbook in AWX/Controller.** It forces creators to explicitly bind the code source (Project), target machines (Inventory), authentication (Credentials), execution runtime (Execution Environment), and run policy. Each Launch creates a Job with traceable logs and history without directly modifying Git playbook content.

To use Job Templates consistently across many machines, start **read-only on a canary**, verify SCM revisions and EE image digests, enforce least-privilege credentials, and expand only after inspecting Job Events/Verification checks. Combining RBAC, Vault, roles, collections, dynamic inventory, and check mode properly turns Ansible automation from ad-hoc CLI commands into a reproducible, controlled, and auditable operational workflow.
