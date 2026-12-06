# Declaring Inventories, Sync Sources, and Credentials in AWX / Automation Controller

When running Ansible from a personal machine, operators typically pass `-i inventory.yml`, an SSH key, a Vault password, and a playbook directly. In environments spanning multiple teams, dozens of inventories, and hundreds of hosts, that workflow makes access control, machine list synchronization, and tracking who used which credential difficult. **AWX** and **Red Hat Ansible Automation Controller** add a management UI, API, RBAC, scheduling, and job history to centralize these tasks.

This lesson belongs to the **AWX and Controller** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It ties together inventory, connectivity, playbooks, Jinja2 variables, roles, collections, Vault, and pre-run checks into a centralized governance workflow. The topic is **declaring inventories, configuring sync sources, and selecting the right credentials**; the goal is not blindly clicking through screens, but understanding where data originates, what permissions are needed, and when a job is truly authorized to connect to target hosts.

> **Version scope:** AWX is the upstream project; Automation Controller is a product within the Red Hat Ansible Automation Platform ecosystem. Menu names, navigation paths, capabilities, and permission policies may differ across releases. The UI steps below describe **common concepts and configuration fields**; always verify against the specific AWX/Controller version installed by your organization.

After this lesson, you can:

- Distinguish **Organization**, **Project**, **Inventory**, **Host**, **Group**, **Inventory Source**, **Credential**, **Execution Environment**, and **Job Template**.
- Declare manual inventories or sync from SCM/cloud repositories using a clear data contract.
- Set up the flow **Project update → Inventory source sync → host verification → Job Template launch**.
- Select credentials for SCM, cloud inventory sources, target host connections, and Ansible Vault decryption without hardcoding secrets into inventories.
- Troubleshoot sync errors, host/group variables, access permissions, job scope, and execution history.
- Design lab inventories, test before rollout, and avoid accidentally targeting production.

## 1. The big picture

```mermaid
flowchart TD
    R["Git/SCM: playbooks, roles, inventory files"] --> P["Project in AWX/Controller"]
    CLOUD["Cloud API: VMs, tags, state"] --> SRC["Inventory Source / Sync"]
    P --> SRC
    SRC --> INV["Inventory: groups + hosts + variables"]
    MANUAL["Manually declared hosts/groups"] --> INV
    P --> JT["Job Template"]
    INV --> JT
    EE["Execution Environment: ansible-core + collections"] --> JT
    SSH["Machine credential"] --> JT
    VAULT["Vault credential"] --> JT
    JT --> JOB["Job executes playbook under granted permissions"]
    JOB --> NODE["Managed hosts"]
    SCM["Source Control credential"] --> P
    CLOUDC["Cloud provider credential"] --> SRC
```

An Ansible job requires at least **playbook code**, **a host list**, **a compatible execution runtime**, and **access to target hosts**. AWX/Controller lets you govern these four pieces as reusable, access-controlled objects.

| Object | What does it represent? | Example |
| --- | --- | --- |
| **Organization** | Administrative boundary organizing projects, inventories, credentials, and users/teams | `Platform-Lab` |
| **Project** | Playbook/role/collection source code from Git or a configured source | Repository `infra-ansible` |
| **Inventory** | Set of hosts/groups and Ansible variables used during runs | `lab-app`, `staging-app`, `prod-app` |
| **Host** | Logical machine or device in an inventory | `app-lab-01` |
| **Group** | Collection of hosts targeted via `hosts:` or host patterns | `app`, `db`, `web` |
| **Inventory Source** | Source that populates or refreshes hosts/groups/vars into an inventory | File in a Project, AWS EC2 plugin |
| **Credential** | Authentication data and secret injection mechanism for a task | SCM, Machine, Cloud, Vault |
| **Execution Environment (EE)** | Ansible runtime containing dependencies | Image containing `ansible-core`, `amazon.aws` |
| **Job Template** | Reusable configuration to launch a playbook | `Check lab connectivity` |
| **Job** | A single execution instance storing status, output, and metadata | Template run at 09:00 |

**Do not confuse Inventory with Inventory Source:** an inventory is the set of hosts/groups used by a job; a source is how that data is refreshed. One inventory may contain manually added hosts or synced hosts, and the handling policy between them must be explicitly defined.

## 2. Three data flows and separated permissions

At least three activities require distinct credentials:

1. **Project update:** Controller pulls code from a private repository. It needs a **Source Control credential** with repository read permission.
2. **Inventory sync:** Controller reads an inventory file inside a Project or calls a cloud API to discover hosts. If querying a cloud, it needs a **cloud credential** permitted to query those resources.
3. **Job launch:** Controller connects to hosts to run a playbook. It needs a **Machine credential** (e.g., SSH key/password) or device-appropriate connection credential; if the playbook uses Vault variables, it also needs a **Vault credential**.

| Activity | Input | Required permissions | Output |
| --- | --- | --- | --- |
| Sync Project | Git URL, branch/revision | Source read permission, deploy key/token | Playbooks and inventory files updated |
| Sync Inventory Source from SCM | Updated Project, source path | Read Project and execute inventory sync | Hosts, groups, variables loaded |
| Sync Inventory Source from cloud | Query/plugin config, cloud credentials | Cloud API read rights, e.g., list/describe instances | Hosts/groups reflecting cloud state at sync time |
| Run Job Template | Playbook, inventory, EE, credentials | Launch permission and host access | Job result and changes on target hosts |

For example, a successful AWS EC2 sync proves Controller can **list instances** via API, **not** that Controller can SSH into those instances. Conversely, a valid SSH key does not replace read access to a private Git repository during Project updates.

### Credentials have two lifecycles

- **Storage / provisioning:** AWX/Controller manages credentials and usage rights via platform data protection, roles/permissions, and provisioning flows.
- **Execution:** sensitive values are injected into the required task. Unsafe modules, playbooks, child scripts, stdout, or callbacks can still leak secrets once injected.

Putting a credential into AWX does not mean every task is automatically safe. You must still use `no_log: true` when handling secrets, restrict who views job output, never print credentials with `debug`, and constrain runner/EE privileges.

## 3. Declaring a manual inventory

Manual inventories suit small labs, rarely changing devices, or purposefully curated host sets. Suppose we have two test Ubuntu VMs:

| Logical host | Example management IP | Group |
| --- | --- | --- |
| `app-lab-01` | `192.0.2.21` | `app` |
| `app-lab-02` | `192.0.2.22` | `app` |

`192.0.2.0/24` addresses are reserved for documentation; replace them with authorized lab hosts when practicing.

### Conceptual UI steps

1. Create/select Organization `Platform-Lab` if your account holds appropriate rights.
2. Under **Inventories**, create a standard inventory named `lab-app` under the right Organization.
3. Create Group `app`; add two Hosts or create Hosts first and link them to the Group.
4. Under Host Variables, add only non-sensitive data like `ansible_host`, plus `ansible_port` if required.
5. Under Group Variables, set shared settings like `ansible_connection: ssh` or non-sensitive application variables.
6. Verify the host/group lists, host enabled states, and the scope targeted by the Job Template.

Example **host variables** for `app-lab-01`:

```yaml
ansible_host: 192.0.2.21
```

Example **group variables** for `app` when targets are SSH-managed Linux hosts:

```yaml
ansible_connection: ansible.builtin.ssh
ansible_python_interpreter: /usr/bin/python3
```

`ansible_python_interpreter` must match the actual target image; do not force `/usr/bin/python3` if that path does not exist on the target host. Usernames and auth data can be supplied through the Job Template's Machine credential rather than hardcoded in inventory.

### Equivalent file structure

In a standard Ansible project, the inventory above can be described in YAML:

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.21
        app-lab-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_connection: ansible.builtin.ssh
```

**Data equivalence does not mean Controller performs two-way syncing.** Managing hosts manually in the UI will not alter Git files. Using a Git source updates the UI per sync rules; manual UI edits can cause conflicts.

### When should you avoid manual inventories?

If cloud autoscaling frequently creates/destroys instances or IPs change on redeploy, manually typed inventories quickly become stale. Use a cloud inventory source or infrastructure-as-code-managed source with sync and verification procedures instead.

## 4. Syncing inventory from a Project / SCM

When teams want to review inventory changes via pull requests, inventory files can live in the same repository as playbooks or in a separate config repository.

Example:

```text
infra-ansible/
├── inventories/
│   ├── lab/
│   │   └── hosts.yml
│   └── prod/
│       └── hosts.yml
├── roles/
│   └── baseline/
│       └── tasks/main.yml
├── preflight.yml
└── deploy.yml
```

**`inventories/lab/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.21
        app-lab-02:
          ansible_host: 192.0.2.22
```

In the AWX/Controller UI, conceptual configuration flow:

1. Create **Project** `infra-ansible` with appropriate **SCM Type**, Git URL, branch/revision, and Source Control credential if private.
2. Run **Project Update** so Controller checks out the right repo version and verify it contains `inventories/lab/hosts.yml`.
3. Create Inventory `lab-app` inside the Organization.
4. Add an **Inventory Source** of type **Sourced from a Project** (exact label depends on version), select the updated Project, and specify path `inventories/lab/hosts.yml`.
5. Run **Inventory Source Update/Sync** and verify group `app` contains the two hosts and their expected addresses.
6. Create a Job Template specifying the Project, Inventory `lab-app`, playbook, and appropriate credentials.

The source path must be readable by the Controller version and inventory plugin. Always use a **relative path inside the Project**, never an absolute path from a personal workstation.

### Project update differs from Inventory sync

The two stages are not synonymous:

```mermaid
flowchart LR
    G["New Git commit"] --> PU["Project Update"]
    PU --> FILE["Updated inventory file in Project"]
    FILE --> IS["Inventory Source Sync"]
    IS --> H["Hosts/groups in Inventory"]
    H --> J["Job Template Launch"]
```

If Git changed `app-lab-02` to a new IP yet Controller **has not updated the Project or synced the Inventory Source**, jobs may still target the old list. Similarly, a successful `Project Update` does not guarantee the Inventory Source re-synced unless workflows or update options are configured to do so.

### Update policies must be chosen deliberately

Some AWX/Controller releases offer options like:

- **Update on launch:** refreshes the source when the linked template/job launches, following Controller cache rules.
- **Cache timeout:** avoids excessive re-syncs while accepting a window where data may be slightly stale.
- **Scheduled update:** syncs on a timer, useful for cloud discovery or frequently used inventories.
- **Overwrite / overwrite variables:** handles existing hosts/groups/vars on re-sync; may wipe manual edits or alter how variables merge.

Exact option names and semantics must be verified against the deployed version. **Do not blindly enable overwrite on inventories mixing automated sources with manual edits.**

## 5. Dynamic cloud inventory: syncing against live state

An inventory source can query cloud APIs to discover matching machines. In many modern setups, one pattern uses an **inventory plugin file inside a Project**, while Controller runs the source update using an Execution Environment containing the needed collection and a cloud credential granted to the source.

Suppose you want to find running EC2 instances in `ap-southeast-1` tagged `Environment=lab` and `Role=app`.

**`inventories/lab/aws_ec2.yml`**

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

filters:
  "tag:Environment": lab
  "tag:Role": app
  instance-state-name: running

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address

keyed_groups:
  - prefix: role
    key: tags.Role
  - prefix: env
    key: tags.Environment
```

Here:

- `amazon.aws.aws_ec2` comes from the `amazon.aws` collection, **not `ansible.builtin`**.
- `regions` and `filters` restrict queried resources. Never ingest an entire cloud account and hope `--limit` will always save production.
- `hostnames: instance-id` uses an ID stable across an instance's lifecycle, reducing collisions from duplicate `Name` tags.
- `compose.ansible_host` uses the private IP; Controller/EE needs network routing to the private subnet.
- `keyed_groups` creates groups from tags, such as `role_app` and `env_lab` when those tags exist as expected.

**Mandatory requirement:** the source must execute inside an EE containing `amazon.aws` and compatible cloud SDK libraries. The AWS credential should only have required read permissions (e.g., describing instances/tags), not unrestricted create/delete rights. Instance roles/workload identities may be preferred where supported; never hardcode AWS access keys inside plugin files.

### Is a cloud source always up to date?

No. It is a snapshot at **sync time**. Newly autoscaled instances, recently terminated VMs, or changed IPs will not appear in Controller's Inventory until the source syncs again. A failed source update also does not necessarily mean Controller cleared stale inventory data.

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| New host missing | Not synced yet, wrong tag filter, wrong region | Source update timestamp, query, and VM state |
| Zero hosts returned | Cloud credential lacks permission, wrong account/region, tag mismatch | Sync job log and cloud permissions |
| Host exists but SSH fails | Private IP unreachable, wrong SSH key, blocked by security group | Network path from EE to host, Machine credential |
| Host/group names unexpected | `hostnames`, `keyed_groups` settings | Plugin output and actual generated group names |
| Terminated host still present | Inventory source hasn't run or data is stale | Sync status, cache, overwrite policy |
| Sync succeeds yet Job Template lacks hosts | Job selects wrong inventory, bad limit, or host disabled | Selected inventory and host pattern |

When using dynamic inventory in rapidly autoscaling environments, you may need tighter sync intervals, smaller batch runs, or an image/bootstrap/agent pattern. Inventory sources do not turn Ansible into an EC2 lifecycle manager replacing Terraform or autoscaling groups.

## 6. Credentials: using the right type for the right step

A Credential is attached to a Project, Inventory Source, Job Template, or related activity depending on Controller capabilities. Credentials stored in AWX/Controller can grant **Use** rights to people/groups needing to run jobs without letting them read plaintext secrets. Still, anyone with broad rights to edit playbooks/jobs can attempt to expose runtime secrets; combine Project, Job Template, and execution environment access controls.

### 6.1. Source Control credential

Used when Controller needs to read a private Git repository. For example, a credential holding a deploy key or token with **read-only** repository access.

Do not use a personal access token with write rights across an entire organization if you only need to check out playbooks. Likewise, do not put Git tokens in `group_vars` expecting Project Update to use them.

### 6.2. Machine credential

Used for Ansible connections to Linux/Unix hosts over SSH, including username, SSH private key/password, and privilege escalation data when needed. A Machine credential can store privilege escalation details per policy.

When both Project Sync and Inventory Sync pass yet the playbook still fails with `UNREACHABLE`, check **Machine credential, host key, SSH port, network, and Python on the host**, rather than blaming the inventory source.

In some setups, the same logical group structure requires distinct credentials per environment or host class. Separate `lab-ssh`, `staging-ssh`, and `prod-ssh` so production privileges are never exposed to lab jobs just because they share a playbook.

### 6.3. Vault credential

Used when playbooks or inventories contain **Ansible Vault-encrypted files/values**. Controller injects the decryption password at run time; if using multiple vault IDs, configure matching credentials/labels per version capabilities.

For instance, a repo contains an encrypted `group_vars/app/vault.yml`. Having a Vault credential lets the job decrypt the file when loading variables; it **does not** create variable `app_db_password` if the file/source lacks that variable, nor does it make `debug` tasks safe.

### 6.4. Cloud credential

Used when an Inventory Source or playbook must call cloud APIs. For example, an AWS credential scoped solely to listing EC2 instances for source sync. If a playbook provisions/modifies cloud resources, evaluate separate permissions for that job; never grant `AdministratorAccess` by default for inventory discovery.

A cloud inventory source and a Job Template running on those discovered machines can use **two completely independent credentials**: read-only cloud to discover hosts, and Machine credential to SSH into them.

### 6.5. Custom credentials and other types

AWX/Controller may support **custom credential types** to integrate with secret managers or inject data in custom formats. This is useful when centralizing secrets; review injector definitions, environment variables, temp files, RBAC, and job permissions carefully. Do not create a custom credential type just to dump all secrets into one unrestricted environment variable.

| Credential type | Attached to | Do not substitute for |
| --- | --- | --- |
| Source Control | Git Project update | SSH to managed hosts |
| Machine | Job connecting to Linux/Unix | Cloud API read permissions |
| Vault | Decrypting Vault content inside jobs | SSH login password unless configured otherwise |
| Cloud provider | Cloud Inventory Source or authorized cloud modules | Ansible Vault password |
| Custom | Specialized auth backend integration | Access control outside AWX/Controller |

**Principle:** credentials for a phase are granted only to that phase with least privilege. Credential names like `prod-ssh` are administrative labels, not replacements for enforcing actual IAM, SSH, network ACL, or User/Team restrictions.

## 7. Execution Environment is also a mandatory dependency

An Execution Environment (EE) is the Ansible runtime, usually packaged as a container image. It must contain `ansible-core`, Ansible collections, plugins, and Python dependencies required by the job type.

For example:

- A playbook using only `ansible.builtin.file`, `package`, `service` on Ubuntu can use a compatible basic EE.
- An Inventory Source using `amazon.aws.aws_ec2` requires an EE with `amazon.aws` and a compatible cloud SDK.
- A playbook managing Cisco IOS requires `cisco.ios`, `ansible.netcommon`, and proper `network_cli` transport.

**Distinguish two execution places:** one EE may run the Inventory Source update while another runs the Job Template. If source sync lacks a plugin, having that plugin in the job EE will not fix inventory discovery. Conversely, a successful source update does not prove the job EE has the modules required by the playbook.

For production, pin EE images by tested immutable tags/digests, track collection versions, and manage image updates through change control. Avoid depending on mutable `:latest` tags that can change between launches.

## 8. Job Template: connecting Project, Inventory, and Credentials

Once inventories and sources are declared, the Job Template combines those components into an authorized run.

Example Job Template `Check lab connectivity`:

| Conceptual field | Illustrative value |
| --- | --- |
| Name | `Check lab connectivity` |
| Job Type | `Run` |
| Project | `infra-ansible` |
| Inventory | `lab-app` |
| Playbook | `preflight.yml` |
| Execution Environment | EE with Ansible dependencies installed |
| Credentials | `lab-ssh` and Vault credential if needed |
| Limit | Optionally `app-lab-01` for canary test |
| Verbosity | Moderate log level, avoiding exposure of sensitive data |

### `preflight.yml`: verifying scope before making changes

```yaml
---
- name: Check application connectivity in lab
  hosts: app
  gather_facts: false

  pre_tasks:
    - name: Block wrong example inventory scope
      ansible.builtin.assert:
        that:
          - inventory_hostname is match('^app-lab-[0-9]+$')
          - ansible_host is defined
        fail_msg: "Host or connection variable does not match lab inventory."

  tasks:
    - name: Wait for Ansible connection
      ansible.builtin.wait_for_connection:
        timeout: 45

    - name: Gather minimal facts on Linux
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Display hostname and distribution
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
```

This playbook is read-only; it assumes targets are Linux hosts with Python, SSH, and sufficient rights to run `setup`. `wait_for_connection` verifies only Ansible reachability, not application health or end-user availability.

The `app-lab-*` regex condition in this example is an **accidental host-selection guardrail**, not an ACL: anyone able to edit the playbook or inventory could modify the check. Production access must be enforced by AWX/Controller RBAC, credentials, runners, networks, and target-host authorization.

To perform equivalent checks outside Controller against SCM files:

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml preflight.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml preflight.yml --list-hosts
```

These commands only check structure/scope; running the playbook for real requires Machine credentials and network connectivity. AWX/Controller launches use the inventory and credentials **assigned to the Job Template**, not SSH keys sitting in a personal terminal.

## 9. Proper workflow: update code, sync hosts, then launch

A safer release flow:

```mermaid
flowchart TD
    A["Pull request: playbook/role/inventory"] --> B["Review + test/lint"]
    B --> C["Project Update to approved revision"]
    C --> D["Inventory Source Sync"]
    D --> E{"Source update succeeded?"}
    E -->|No| X["Stop, inspect permissions, plugin, sync logs"]
    E -->|Yes| F["Inspect groups, host count, IPs, diff from last run"]
    F --> G{"Host scope valid?"}
    G -->|No| X
    G -->|Yes| H["Job Template: syntax / list hosts / canary"]
    H --> I{"Connection / checks passed?"}
    I -->|No| X
    I -->|Yes| J["Roll out in batches and observe results"]
```

**A critical checkpoint** is host count. If the previous sync returned 20 hosts and this sync returns 0, do not proceed with deployment just because sync reported "no changes" or the UI still displays cached hosts.

For production:

1. Review the Project revision, including inventory/plugin file paths.
2. Run Project and Inventory Source syncs in sequence; record revision and sync timestamp.
3. Verify Controller's host/group list and diffs before/after sync.
4. Confirm job credentials and EE belong to the right environment.
5. Run a canary or pre-change check playbook; expand only if it passes.
6. Enforce approval gates and concurrency locks in the workflow or orchestration tool.
7. Monitor job output and real application health, not just the job's `successful` status.

AWX/Controller versions may support **Workflow Job Templates** to chain Project Update, Inventory Source Update, approvals, and Job Templates; verify exact node types/capabilities per version. Whether using workflows or external CI, ensure **source update failure blocks deployment**.

## 10. Avoiding conflicts between manual data and sync sources

In an inventory with multiple data sources, distinguish three cases:

### 10.1. Manually created host later returned by cloud source

If hostnames match or closely collide, unexpected overrides or variable merges can happen depending on the inventory parser and source policy. Avoid letting multiple sources own the same hosts unless merge rules are explicitly designed and tested.

**Design tip:** keep `lab-static` for fixed hosts and `lab-cloud` for discovery; when combining sources, pick a clear ownership model instead of assuming identical group names mean shared ownership.

### 10.2. Manually editing a Git-sourced variable

Suppose someone edits `ansible_host` directly in the UI during an emergency fix. A subsequent source sync may overwrite it back to Git's value or leave unintended divergence depending on overwrite settings.

**Tip:** for Git-managed inventories, update source data via pull requests and sync; for temporary exceptions, log an owner, expiry, and reconciliation plan.

### 10.3. Source fails while stale inventory remains

A failed sync does not prove current inventory data is accurate. When a cloud API is unreachable, jobs may keep running against stale host lists unless workflows block them.

**Tip:** monitor last sync status and timestamp; enforce a freshness threshold before launching sensitive jobs.

## 11. RBAC by object and environment

Separate groups that **administer AWX objects**, groups **permitted to use credentials**, and groups **permitted to launch Job Templates**. Someone authorized to run a production job does not necessarily need to view private keys, edit SCM Projects, or change inventory sources.

| Illustrative role | Project | Inventory | Credential | Job Template |
| --- | --- | --- | --- | --- |
| Lab dev team | View/edit lab Project per process | View lab inventory | Use `lab-ssh` when needed | Launch lab jobs |
| QA/staging team | Read approved project | View staging inventory | Use staging credentials | Launch staging |
| Production ops team | Scoped per responsibility | Manage/inspect prod inventory | Use production credentials per RBAC | Launch production with approval |
| Inventory sync service account | Read Project or cloud source | Update specific source | Read-only cloud credential | No default deploy launch rights |
| Controller platform admin | Manage platform/RBAC | Administrative function | Sensitive credentials with extra controls | Per operational policy |

AWX/Controller defines specific roles/permissions by object and version. The table above shows **design goals**, not exact API role names. When implementing, apply the narrowest available roles (e.g., appropriate read/use/execute/update) and test using real accounts from each group.

### Easily overlooked permissions

- Editing a **Job Template** can alter the playbook, inventory, or input variables if allowed.
- Editing a **Project/SCM branch** can swap playbook code executed under powerful credentials.
- Editing an **Inventory Source** can broaden the discovered host scope.
- Viewing **Job Output** can expose sensitive data if task logging is sloppy.
- `--limit`, surveys, or extra vars are **not** authorization controls; they are merely runtime input parameters.
- Sharing a single prod Machine credential across multiple inventories can accidentally widen SSH reachability if credential privileges are too broad.

Never allow a job to accept arbitrary inventory, credentials, and playbook choices from user input while attaching production credentials without external validation/approval.

## 12. Troubleshooting: locating the failing layer

| Symptom | Layer to inspect first | What to verify |
| --- | --- | --- |
| Project update fails | SCM URL/branch/credential, network, Git | Project Update job output, repository read permissions |
| Project updated yet host list is stale | Inventory Source | Did source update run after Project Update? Cache timeout |
| Inventory Source reports plugin not found | EE/collection for source sync | Are `amazon.aws` and compatible SDK present in the EE? |
| Cloud sync reports access denied | Cloud credential/policy | IAM, account, region, resource describe permissions |
| Sync returns 0 hosts | Filters/grouping/tags/region | Compare against cloud API, test plugin in a safe environment |
| Host visible in UI yet job says "no hosts matched" | Job Template inventory/host pattern | Selected inventory, `app`/`role_app` group, limit, enabled state |
| Job reports `UNREACHABLE` | Machine credential/network | SSH user/key/port/host key, subnet, firewall, bastion |
| Playbook reports `Decryption failed` | Vault credential/label/password | How the file was encrypted; does job attach matching Vault credential? |
| Ansible module not found | Job EE/collection | EE image, dependency versions, module FQCN |
| Job succeeds yet configuration is wrong | Playbook/vars/role and verification | Facts, variable precedence, post-condition checks on host |
| Sync deletes hosts or variables unexpectedly | Inventory Source overwrite/ownership | Sync policy and upstream source changes |
| Credential missing from user's dropdown | RBAC/organization/credential type | Use permission, scope, shared object grants |

### Connectivity troubleshooting checklist

Suppose `app-lab-01` appears in Inventory yet `Check lab connectivity` fails with `UNREACHABLE`. Investigate in order:

1. Is the host **enabled**, with the right `ansible_host`, and inside the playbook's target group?
2. Is the Job Template targeting **the right `lab-app` inventory**, not `prod-app`?
3. Does the Machine credential have the right username/SSH key and is it attached to the job?
4. Does the EE/controller have network reachability to `192.0.2.21:22` or the actual port?
5. Are the SSH host key and auth policy aligned? Never disable host-key checking to mask issues.
6. If SSH connects yet modules fail, does the target host have a compatible Python?
7. Once connected, do the role/playbook declare `become` and have matching sudo permissions?

These are distinct layers. **Do not modify the inventory source** merely because a job lacks the right SSH key, and **do not grant cloud admin rights** to fix an `UNREACHABLE` error.

## 13. Practice scenarios

**Scenario 1 — Two distinct credentials.** A Project pulling a private repository synced cleanly, yet `preflight.yml` fails to SSH into lab machines. Can you conclude the SCM credential is wrong?

> **Hint:** No. The SCM credential completed code checkout; the job needs its own Machine credential, network connectivity, and host prerequisites.

**Scenario 2 — Stale source update.** A new VM was launched by cloud autoscaling but does not show up in Inventory. Is running a Project Update enough?

> **Hint:** Not necessarily. If the Inventory Source queries the cloud, you must run source sync (or rely on an appropriate schedule) to fetch fresh discovery data, and check filters/tags/region and source status.

**Scenario 3 — One source, two owners.** A team uses a Git inventory file while also editing `ansible_host` manually in the UI. After syncing, the IP reverts. What should be done?

> **Hint:** Establish the source of truth and overwrite policy. If Git owns host variables, make updates via reviewed repository PRs and sync, avoiding two writers.

**Scenario 4 — Confusing Vault permissions.** A job with a Machine credential logs into hosts yet fails to decrypt `group_vars/app/vault.yml`. Why?

> **Hint:** Machine credentials handle host login; the job needs the matching Vault credential/password/label to decrypt encrypted files.

**Scenario 5 — AWS sync succeeds yet job finds no `app`.** The inventory plugin generates group `role_app`, while the playbook specifies `hosts: app`. What happens?

> **Hint:** Host pattern `app` does not match the generated group. Inspect created groups and align the playbook or grouping convention intentionally.

**Scenario 6 — Prod job from a dev account.** A developer can edit the production Project and launch templates using production credentials without viewing passwords. Is there a risk?

> **Hint:** Yes. They can alter code running under privileged credentials to affect systems or exfiltrate runtime data. Protect SCM branches, Projects, Job Templates, launch rights, and runners together.

**Scenario 7 — Plugin missing in EE.** A source uses `plugin: amazon.aws.aws_ec2`, yet inventory sync cannot find the plugin. Should you put an AWS token into host vars to test?

> **Hint:** No. Check the source sync's EE, `amazon.aws` collection, SDK, and cloud credential read rights. Putting tokens in host vars will not install the missing plugin and increases secret exposure risk.

**Scenario 8 — A sync returns 0 hosts.** Should you immediately run the deploy Job Template after inventory sync to "see what fails"?

> **Hint:** No. Investigate source status, why 0 hosts returned, scope, and stale data. For production, an abnormal inventory sync must block deployment.

## 14. Pre-launch configuration checklist

| Check | Pass criteria |
| --- | --- |
| Organization and permissions | Matches environment and admin group |
| Project | Correct repository, branch/commit, and source credential |
| Inventory | Correct name, groups/hosts, no lab/production mixing |
| Inventory Source | Correct source type, path/query, credential, and EE |
| Update/Sync | Succeeded, fresh enough, no unexpected host deletions/duplications |
| Host scope | Host count and groups match expectations; canary runnable |
| Machine credential | Connects to target with least privilege |
| Vault credential | Provided only when decryption needed; matching label/password |
| Job EE | Contains required `ansible-core`, collections, modules/SDK |
| Job Template | Selects proper Project, Inventory, playbook, and credentials |
| Logging | No secrets printed; output/artifact read permissions controlled |
| Production policy | Reviewed, approved, deployment locked, and runbook ready |

## 15. Things to remember

1. **An Inventory is the host/group collection; an Inventory Source is the mechanism refreshing it.** Updating a Project does not guarantee the host list updated.
2. **Credentials match specific tasks:** Source Control reads Git, cloud credentials discover machines, Machine credentials connect to hosts, Vault credentials decrypt secrets.
3. **Execution Environments govern available modules/plugins.** Dynamic inventory sources and job runs can require different dependencies.
4. **Never mix data sources without rules:** manual hosts, Git files, and cloud discovery need explicit owners and sync/overwrite policies.
5. **Successful syncing does not equal safe deployment:** verify host counts, inventory selection, SSH privileges, canary runs, post-conditions, and real impact.
6. **RBAC must guard both code editing and launching**, not just hide passwords. Anyone able to modify playbooks running under prod rights can affect prod.
7. **Isolate environments and guard secrets:** use separate credentials for lab/staging/prod, protect job outputs, require approvals, and prevent concurrent runs when needed.

References: [AWX documentation](https://ansible.readthedocs.io/projects/awx/), [AWX User Guide](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/index.html), [Red Hat Ansible Automation Platform documentation](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/), [Ansible Inventory Guide](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible dynamic inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_dynamic_inventory.html), [Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html).
