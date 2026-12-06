# Running Playbooks with `ansible-playbook`

## 1. What Is `ansible-playbook` Used For?

`ansible-playbook` is the command that executes an **Ansible playbook** against hosts selected from an inventory. A playbook is a YAML file containing one or more *plays*; each play specifies the host group to manage, execution context, and the tasks/roles to run. Tasks invoke modules or actions to bring systems into a desired state, such as installing packages, creating files, managing services, or deploying configuration.

In infrastructure configuration management, the same playbook can be reused across different environments with corresponding inventories and variables. Therefore, beyond knowing command syntax, operators must know **which hosts the command selects, where variables are loaded from, which account it uses, what will change, and how to read the results**.

The most common command:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Where:

- `ansible-playbook`: the CLI program running the playbook on the **control node** (the machine with Ansible installed).
- `-i inventory.yml`: selects the inventory source containing hosts, groups, and variables. An inventory can be a static file, an inventory directory, a script, or an inventory plugin configuration.
- `site.yml`: the playbook file to execute; substitute a name matching your project.

This performs **actual execution**: if plays/tasks are valid and the environment is ready, Ansible can connect to target hosts and apply changes. Options such as `--syntax-check`, `--list-hosts`, and `--check`, covered later, help verify different aspects before modifying configuration.

### Components Working Together During Execution

~~~mermaid
flowchart TD
    CMD["ansible-playbook -i inventory.yml site.yml"] --> LOAD["Load inventory, playbook, config, and variables"]
    LOAD --> SELECT["Select hosts matching hosts and --limit"]
    SELECT --> CONTEXT["Set up connection, become, facts"]
    CONTEXT --> TASKS["Execute tasks and roles per play"]
    TASKS --> MODULES["Modules / action plugins act on hosts"]
    MODULES --> RESULT["Record ok, changed, skipped, failed, unreachable"]
    RESULT --> RECAP["PLAY RECAP per host"]
~~~

The diagram shows the steps conceptually. In practice, Ansible can operate across multiple hosts in parallel, and plugins, callbacks, and handlers participate at various stages.

## 2. Preparing the Environment Before Running

To run a playbook managing Linux machines over SSH, you generally need:

1. A **control node** with a compatible `ansible-core` version installed, capable of running `ansible-playbook`.
2. An inventory pointing to the exact machines to manage; hosts must have reachable addresses or DNS names from the control node.
3. SSH credentials and an account authorized to perform the tasks. If the playbook modifies system files, configure appropriate privilege escalation (`become`).
4. Managed hosts supporting the connection method, interpreter, and prerequisites required by used modules. Most traditional Linux modules require compatible Python on the target host; exceptions exist such as `raw`.
5. Required collections, roles, and plugins available in the control environment; referenced variables, templates, and files must also exist.

Check Ansible on the control node:

~~~bash
ansible --version
ansible-playbook --version
~~~

Output reports the version, Python environment, config path, and installation details. If the command is not found, install Ansible in an appropriate control environment before continuing. Installation methods vary across Linux hosts, WSL, containers, and CI environments.

**Example scope:** system-modifying examples in this lesson target Ubuntu/Debian machines over SSH with `sudo`. Windows hosts typically require WinRM/PSRP and Windows modules; network devices have their own connection plugins and modules. Do not apply a Linux playbook blindly to every host type.

## 3. Creating Your First Inventory and Playbook

Suppose you want to ensure Nginx is installed and running on two Ubuntu/Debian web servers. You can organize the lab directory as follows:

~~~text
ansible-demo/
├── inventory.yml
└── site.yml
~~~

### File `inventory.yml`

~~~yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
        ansible_connection: ssh
~~~

`web01` and `web02` are **inventory hostnames**. `ansible_host` specifies the connection address. `ansible_user` sets the default SSH account for hosts in the `web` group; the `deploy` account must exist on the real hosts with valid authentication configured.

The `192.0.2.x` IPs are for documentation only, not provisioned endpoints. In hands-on testing, replace them with addresses of machines you are authorized to manage.

### File `site.yml`

~~~yaml
---
- name: Standardize web service
  hosts: web
  become: true
  gather_facts: true

  tasks:
    - name: Ensure Nginx package is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600
      tags:
        - packages

    - name: Ensure Nginx is enabled at boot and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
      tags:
        - services

    - name: Report processed host
      ansible.builtin.debug:
        msg: "Completed tasks on {{ inventory_hostname }}"
      tags:
        - report
~~~

Explanation of key fields:

| Key | Role |
|---|---|
| `name` at play/task level | Provides readable names for logs and operational tools |
| `hosts: web` | Selects all hosts belonging to the `web` group in inventory |
| `become: true` | Requests privilege escalation for applicable tasks |
| `gather_facts: true` | Collects target host info before regular tasks |
| `tasks` | List of steps to execute |
| `ansible.builtin.apt` | Manages packages on Debian/Ubuntu systems |
| `ansible.builtin.service` | Manages service state |
| `tags` | Attaches labels to tasks for selective inclusion or skipping |
| `inventory_hostname` | Special variable containing the logical host name in inventory |

The first two tasks declare **desired state**: the package must be present; the service must be enabled and running. When the system is already in that state, appropriate modules usually report `ok` instead of changing anything again. This is the practical meaning of *idempotence*, though not every module or arbitrary script has this property.

### Running the Playbook

From the `ansible-demo` directory, run:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Per the example inventory, the play selects `web01` and `web02`. According to connection settings, Ansible connects via SSH to each address, gathers facts, and executes the tasks. Even when hosts look identical, task results can differ: a machine that already has Nginx receives `ok`, while one without it receives `changed`.

## 4. Safe Practice Without Remote Machine Connections

If you want to practice invoking the command before having two real machines, create a playbook using only `debug` and run it on the control node.

**File `hello.yml`:**

~~~yaml
---
- name: Verify playbook execution syntax on local machine
  hosts: localhost
  gather_facts: false
  connection: local
  tasks:
    - name: Print message
      ansible.builtin.debug:
        msg: "Running Ansible on {{ inventory_hostname }}"
~~~

**Command to run on Linux/WSL with Ansible:**

~~~bash
ansible-playbook -i 'localhost,' -c local hello.yml
~~~

The comma in `'localhost,'` tells Ansible to treat `-i` as an **inline host list**, not a file path. `-c local` requests a local connection; the playbook also declares `connection: local` for clarity. The `debug` task does not alter system configuration and needs no SSH to remote hosts.

Distinguish the two examples:

- `hello.yml` verifies Ansible can load and execute a simple playbook locally.
- `site.yml` actually manages Nginx on remote hosts, requiring network access, SSH, Python, sudo privileges, and corresponding system prerequisites.

## 5. Preflight Checks Before Applying Changes

A useful operational sequence is checking targets, syntax, and anticipated changes before running for real:

~~~bash
# 1. Inspect host/group list after loading inventory
ansible-inventory -i inventory.yml --graph

# 2. Check playbook syntax and statically analyzable elements
ansible-playbook -i inventory.yml site.yml --syntax-check

# 3. Check which hosts each play targets
ansible-playbook -i inventory.yml site.yml --list-hosts

# 4. List tasks Ansible can determine beforehand
ansible-playbook -i inventory.yml site.yml --list-tasks

# 5. View declared tags
ansible-playbook -i inventory.yml site.yml --list-tags

# 6. Predict changes on one host, with diff where supported
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff
~~~

| Check | Helps Confirm | Does Not Guarantee |
|---|---|---|
| `ansible-inventory --graph` | Inventory contains expected groups/hosts | Whether machines are reachable |
| `--syntax-check` | Playbook structure and syntax can be parsed | Whether tasks will succeed at runtime |
| `--list-hosts` | Host scope each play will select | SSH authentication or sudo rights |
| `--list-tasks` | Tasks known at listing time | All dynamically loaded runtime tasks |
| `--list-tags` | Tags discoverable beforehand | Whether all dynamic branches will execute |
| `--check` | Predicted changes as supported by modules | Real execution outcome in every scenario |
| `--diff` | Diff for supporting modules/actions | Showing all changes, or safety for secrets |

`--check` **is not a full sandbox simulation**. Some modules lack full check-mode support, some tasks are skipped, and tasks depending on earlier operations' output can behave differently during a real run. `--diff` can sometimes print configuration file contents holding sensitive data; protect logs and use `no_log: true` on tasks that truly need output suppression.

For multi-host deployments, verify one representative host before expanding to the entire group; other hosts may have different OS versions or initial states.

## 6. Key Options of `ansible-playbook`

### 6.1. Selecting Inventory and Limiting Hosts

~~~bash
# Specify a static inventory
ansible-playbook -i inventory.yml site.yml

# Run only on web01 (if that host already matches the play)
ansible-playbook -i inventory.yml site.yml --limit web01

# Select only the web group (if the play also matches)
ansible-playbook -i inventory.yml site.yml --limit web

# Inspect scope before executing
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --list-hosts
~~~

`--limit` only **narrows** hosts already matched by `hosts` in each play; it never adds a host outside the play's scope. For example, if a play declares `hosts: database`, `--limit web01` will not force that play to run on `web01`.

You can use host patterns with intersections, unions, and exclusions, such as `'web:&prod'` to select hosts in both `web` and `prod`. Quote patterns appropriately so the shell does not interpret special characters.

### 6.2. Specifying Accounts, SSH Keys, and Privilege Escalation

~~~bash
# SSH account for the run, when no higher-precedence source overrides it
ansible-playbook -i inventory.yml site.yml -u deploy

# Specify private key file for SSH
ansible-playbook -i inventory.yml site.yml \
  --private-key ~/.ssh/ansible_deploy

# Request privilege escalation and prompt for sudo password when needed
ansible-playbook -i inventory.yml site.yml \
  --become --ask-become-pass
~~~

Respectively, `-u` is short for `--user`; `-b` for `--become`; `-K` for `--ask-become-pass`. If you use an SSH agent or another authentication method, specifying a private key on the CLI may not be necessary. Never pass SSH or sudo passwords as plaintext strings on the CLI.

**Note on precedence:** a host variable such as `ansible_user` in inventory can override `-u`. The `remote_user` keyword in a playbook and connection variables follow specific precedence rules. When `-u` still connects as a different account, check inventory and host variables first.

### 6.3. Adjusting Parallel Worker Processes

~~~bash
# Run up to 10 worker forks per Ansible configuration
ansible-playbook -i inventory.yml site.yml --forks 10
~~~

`-f` is short for `--forks`. It controls Ansible's concurrency level, while task order, execution strategy, and `serial` limits in the playbook continue to govern how many hosts are processed at each stage. Increasing forks does not make every operation safe to run concurrently.

### 6.4. Filtering Tasks by Tag

Since `site.yml` defines the tags `packages`, `services`, and `report`, you can run:

~~~bash
# Run only tasks tagged packages
ansible-playbook -i inventory.yml site.yml --tags packages

# Skip tasks tagged report
ansible-playbook -i inventory.yml site.yml --skip-tags report
~~~

Tags **filter tasks**, not hosts. When a playbook involves roles, includes/imports, or dynamic tasks, tag inheritance and selection can be more subtle; always verify with `--list-tags` and `--list-tasks`, and test real execution when needed.

Running only the `services` tag on a host that does not yet have the Nginx package installed can fail due to missing prerequisites. Design tags around meaningful operational groups rather than assuming tasks are completely independent.

### 6.5. Passing Variables for a Run

Playbooks can use variables rather than hardcoding every parameter:

~~~yaml
---
- name: Display deployment target
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
  tasks:
    - name: Print release channel
      ansible.builtin.debug:
        msg: "Release channel: {{ release_channel }}"
~~~

Save this playbook as `release.yml`, then run with extra vars:

~~~bash
ansible-playbook -i inventory.yml release.yml \
  -e release_channel=canary
~~~

Here, extra vars override `release_channel: stable` declared at the play level. The command prints `canary` on selected hosts.

For multiple variables or explicit data types, use a file:

~~~yaml
# vars/staging.yml
release_channel: canary
max_connections: 200
feature_enabled: true
~~~

~~~bash
ansible-playbook -i inventory.yml release.yml \
  --extra-vars "@vars/staging.yml"
~~~

`-e` and `--extra-vars` supply variables with **very high precedence**, unlike most ordinary CLI options. The `-e key=value` form typically parses values as strings; use YAML/JSON when numbers, booleans, lists, or mappings need their proper types.

### 6.6. Increasing Verbosity and Task-by-Task Control

~~~bash
# Increase detail for troubleshooting
ansible-playbook -i inventory.yml site.yml -vvv

# Prompt for confirmation before each task
ansible-playbook -i inventory.yml site.yml --step

# Start at the task with the matching name
ansible-playbook -i inventory.yml site.yml \
  --start-at-task "Ensure Nginx is enabled at boot and running"
~~~

`-v`, `-vv`, and `-vvv` increase log verbosity; excessive verbosity can leak sensitive information in unprotected environments. `--step` is intended for interactive execution and unsuitable for unattended automated pipelines. `--start-at-task` has limitations with dynamically included tasks; skipping earlier tasks can also omit required prerequisites.

## 7. Reading Output After Execution

Ansible normally prints each task along with per-host outcomes. An abbreviated illustration:

~~~text
PLAY [Standardize web service] ****************************************

TASK [Gathering Facts] ***********************************************
ok: [web01]
ok: [web02]

TASK [Ensure Nginx package is installed] ******************************
ok: [web01]
changed: [web02]

TASK [Ensure Nginx is enabled at boot and running] *******************
ok: [web01]
changed: [web02]

PLAY RECAP ***********************************************************
web01 : ok=4 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
web02 : ok=4 changed=2 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

Main statuses:

| Status | Meaning During Analysis |
|---|---|
| `ok` | Task succeeded; typically reports no change for state-managing tasks |
| `changed` | Task reported a state change; not necessarily an error |
| `skipped` | Task did not execute, e.g., due to a `when` condition, tags, or another context rule |
| `failed` | Task ran and reported failure |
| `unreachable` | Could not connect or establish the required session with the host |
| `rescued` | Failure was handled by a block's `rescue` section |
| `ignored` | Error was ignored per configuration, e.g., `ignore_errors` |

The `ok` count in `PLAY RECAP` is the number of successful tasks as counted by Ansible, which includes tasks marked `changed`. Do not interpret `ok=4 changed=2` as six separate tasks. The output above is illustrative only; actual task counts vary by facts, tags, conditions, handlers, and Ansible version.

**When a command fails, examine both the specific error message and `PLAY RECAP`.** In pipelines, the process exit code also matters; do not assume every non-zero exit code means only a connection error, as Ansible has multiple error classes.

## 8. Common Errors When Running `ansible-playbook`

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `No inventory was parsed` or unexpected host list | Wrong inventory path, plugin failed to load, or invalid format | Confirm `-i`, run `ansible-inventory --graph` |
| `Could not match supplied host pattern`, `skipping: no hosts matched` | `hosts`/`--limit` does not match host or group names | Compare with `--list-hosts`; use inventory hostnames rather than guessing from IPs |
| `UNREACHABLE` or SSH timeout | Wrong IP/DNS, routing, firewall, port, or connection plugin | Inspect `ansible_host`, `ansible_port`, SSH, and network ACLs |
| `Permission denied` | Wrong account, key, or authentication method | Check `ansible_user`, SSH agent, key file, login policy |
| `Missing sudo password`, `become` failed | Missing escalation rights or missing credentials | Check `become`, sudo rights; use `-K` when permitted by policy |
| Module reports missing Python on Linux | Target machine lacks a compatible interpreter | Check Python and `ansible_python_interpreter`; consider bootstrap needs |
| `couldn't resolve module/action` | Wrong FQCN, missing collection/role, or invalid invocation syntax | Check module name, installed collections, and playbook dependencies |
| Tasks run on unintended hosts | `hosts: all` too broad or forgot `--limit` | Always run `--list-hosts` before executing |
| `--check` succeeds yet real run fails | Check mode does not simulate all changes or runtime conditions | Test on one real host or small group and verify dependencies |
| Running only `--tags` fails | Skipped prerequisite setup task | Check task order and dependencies |
| `-u` fails to change connection user | `ansible_user` or higher-precedence variable overrides it | Inspect loaded hostvars and precedence rules |

You can test connectivity separately before running a Linux playbook if real hosts have SSH and Python:

~~~bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
~~~

`ansible.builtin.ping` tests Ansible connectivity and module execution capability—**not ICMP ping**. For Windows, network devices, or specialized transports, use the appropriate module and connection plugin.

## 9. Running Playbooks with Roles, Collections, and Vault

As projects grow, playbooks often invoke roles while configuration lives inside roles/collections:

~~~yaml
---
- name: Configure application servers
  hosts: app
  become: true
  roles:
    - company.platform.web
~~~

Here, `company.platform.web` is an illustrative collection-qualified role name; replace it with an actual installed role. Inventory still determines which hosts belong to `app`, while the role organizes tasks, handlers, variables, and related assets. `-i`, `--limit`, `--check`, and `--diff` work the same way.

If a playbook uses data encrypted with **Ansible Vault**, supply an appropriate decryption method. For example:

~~~bash
ansible-playbook -i inventory.yml site.yml \
  --vault-id prod@prompt
~~~

This prompts for the secret to decrypt Vault content labeled `prod`, depending on your configuration and encryption setup. `--vault-id` supports multiple password sources, not only `@prompt`. In automated pipelines, supply secrets via an approved secrets mechanism and keep them out of logs.

Vault protects data **at rest**; once decrypted in memory during execution, values must still be handled carefully. Use `no_log: true` on tasks that might expose passwords or tokens in output, and avoid passing plaintext secrets directly via `-e`.

## 10. Controlled Multi-Host Rollout Workflow

Suppose a playbook has been verified in a test environment and you want to roll it out progressively to web servers:

~~~bash
# Preflight checks
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts

# Preview changes on one host
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

# Execute for real on the first host after confirming scope
ansible-playbook -i inventory.yml site.yml --limit web01

# Expand to the web group if verification passes
ansible-playbook -i inventory.yml site.yml
~~~

The final command selects both `web01` and `web02`; even though `web01` was already updated, re-running properly written state-managing modules normally produces no unnecessary changes.

In larger systems, if you want to restrict how many hosts are affected simultaneously, set `serial` on the play:

~~~yaml
---
- name: Configure web servers in batches
  hosts: web
  serial: 1
  become: true
  tasks:
    - name: Ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
~~~

`serial: 1` processes selected hosts in batches of one host for this play. It helps support controlled rollouts, though it **does not automatically verify application health** or restore services if a task breaks the application; those checks must be designed explicitly.

For critical configurations, standardize how you manage inventory, Jinja2 variables, SSH/sudo rights, Vault, roles/collections, and run logs. A rollout can be considered well-verified when you know **which hosts were selected, which playbook command ran, what statuses tasks reported, and what the actual post-deployment system behavior is**.

## 11. Self-Check Exercises

Use `hello.yml` from Section 4 first to get comfortable invoking the command, then examine `inventory.yml` and `site.yml` from Section 3:

1. Run `ansible-playbook -i 'localhost,' -c local hello.yml`. Identify `PLAY`, `TASK`, and `PLAY RECAP` in the output.
2. Run `ansible-inventory -i inventory.yml --graph` and verify whether aliases `web01` and `web02` belong to the `web` group.
3. Run `ansible-playbook -i inventory.yml site.yml --list-hosts` and compare with `--limit web01 --list-hosts`. Explain why no remote connection is needed to inspect scope.
4. Run `--syntax-check` and `--list-tags`; identify which tasks are selected by `packages`, `services`, and `report`.
5. When you have an authorized lab machine, run `--limit web01 --check --diff` before running for real on `web01`. Compare `changed` and `ok` counts across two consecutive runs.
6. Try running with `--tags packages` on a machine with prerequisites ready. Explain why selecting a single tag can omit dependent steps.
7. If connecting with the wrong user, compare `-u` against `ansible_user` in inventory and explain why a CLI flag does not automatically override a connection variable.

When operating playbooks, follow the sequence: **select inventory → confirm hosts → check syntax/tasks → preview changes → run on a small scope → read recap and verify actual state → expand scope**. Mastering this workflow is the foundation for applying Ansible consistently across fleets, from small playbooks to systems built with roles, collections, Jinja2 variables, and Vault.
