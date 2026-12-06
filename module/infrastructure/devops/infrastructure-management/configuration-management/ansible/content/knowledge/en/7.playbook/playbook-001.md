# YAML Structure of Playbooks, Plays, and Task Lists in Ansible

Ansible automates infrastructure configuration through **playbooks**: YAML files that describe which machines need to be managed and which tasks should be executed on them. Instead of logging into each machine to install software, edit files, or start services, operators declare the desired state in a playbook and use Ansible to apply it to a group of hosts selected from the inventory.

To read, write, and validate playbooks properly, you first need to distinguish three structural levels: **playbook → play → task**. This is the foundation for learning modules, Jinja2 variables, inventory, roles, collections, handlers, and change-checking mechanisms before execution.

## Learning Objectives

After this lesson, you will be able to:

- Explain how a playbook, play, and task differ and how they relate to each other.
- Correctly read YAML structures including lists (sequences), mappings, nesting, and indentation.
- Write a playbook with `hosts`, `gather_facts`, `vars`, and `tasks`.
- Recognize tasks that call Ansible modules via Fully Qualified Collection Names (FQCN).
- Understand when multiple plays are needed, as well as the placement of `handlers`, `pre_tasks`, `post_tasks`, and task-level conditions.
- Use `ansible-playbook --syntax-check`, `--list-hosts`, and `--list-tasks` to verify before execution.

## 1. Three Structural Levels: Playbook, Play, and Task

A playbook is a **YAML document whose root element is a list of plays**. Each play specifies a target host set and the work to run on those hosts. Within a play, `tasks` is a list of tasks in declared order.

```text
playbook.yml                     # A playbook file
|
+-- Play 1                      # An element of the root YAML list
|   +-- name
|   +-- hosts                   # Groups/hosts selected from inventory
|   +-- gather_facts, vars, ...
|   +-- tasks                   # List of tasks
|       +-- Task 1             # Calls a module/action
|       +-- Task 2
|       +-- Task 3
|
+-- Play 2                      # Can select a different host group
    +-- hosts
    +-- tasks
        +-- Task 1
        +-- Task 2
```

| Level | YAML Data Shape | Responsibility |
| --- | --- | --- |
| **Playbook** | List (`- ...`) at the root level. | Groups one or more plays into an automation workflow. |
| **Play** | A mapping inside the playbook list. | Declares the host set and execution context: privileges, variables, facts, tasks, handlers, etc. |
| **Task** | A mapping inside the `tasks` list. | Calls a module/action with parameters; may include conditions, loops, registered results, etc. |

Minimal example:

```yaml
---
- name: Check web servers
  hosts: web
  gather_facts: false
  tasks:
    - name: Display current host name
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
```

Let's read the example **from outside in**:

1. `---` marks the start of a YAML document; it can be omitted in many cases, though it is generally good practice to keep it for readability.
2. The `-` before `name: Check web servers` starts the **first play** of the playbook.
3. `hosts: web` instructs Ansible to select machines belonging to the `web` group from the inventory.
4. `gather_facts: false` disables the automatic target host information gathering step for this play.
5. `tasks:` opens **a list**; the `-` underneath it starts a task.
6. `ansible.builtin.debug` is the module name; `msg` is a parameter of the module.
7. `{{ inventory_hostname }}` is a Jinja2 expression referencing the current host name in the inventory.

The `debug` command in the example only prints a message. This playbook does not need SSH to run the module on target machines for a simple `debug` task, though Ansible still needs to resolve hosts from the inventory and may require a connection for other modules or the fact-gathering step if enabled.

## 2. YAML Rules That Govern Structure

Ansible parses playbooks according to YAML rules. **Indentation is syntax**, not decoration. Misplacing a level by one indent can turn a task into a play attribute, cause variables to be misinterpreted, or trigger a parser error.

### 2.1. Mappings and Sequences

A **mapping** uses `key: value` pairs, for example:

```yaml
hosts: web
gather_facts: false
become: true
```

A **sequence** uses `-` markers at the same indentation level:

```yaml
- nginx
- curl
- git
```

A playbook combines both: the root is a sequence of plays; each play is a mapping; the `tasks` field contains a sequence of task mappings.

```yaml
---
- name: First play
  hosts: web
  tasks:
    - name: Task A
      ansible.builtin.debug:
        msg: A
    - name: Task B
      ansible.builtin.debug:
        msg: B
```

The example above contains **one play and two tasks**, because there is only one `-` at the root level, while there are two `-` markers under `tasks:`.

### 2.2. Indentation and Colons

You should use **two spaces per level**, consistently throughout the entire file. Never use tabs for YAML indentation.

```yaml
---
- name: Proper indentation example
  hosts: all
  tasks:
    - name: Print message
      ansible.builtin.debug:
        msg: "Hello"
```

The hierarchy here is:

- `name`, `hosts`, and `tasks` are at the same level inside the play.
- `- name: Print message` is an item in the `tasks` list.
- `ansible.builtin.debug` is a key of the task, at the same level as `name`.
- `msg` is a parameter inside the `ansible.builtin.debug` module.

For mappings, a space after `:` is normally required. Use quotes when a string contains special characters that can be misparsed (such as `:` followed by a space or `#`), or when you want to explicitly represent a value as a string. Boolean `true`/`false` values must be distinguished from the strings `"true"`/`"false"`.

### 2.3. Comments, Strings, and Jinja2 Expressions

```yaml
---
- name: YAML and Jinja2 example
  hosts: all
  gather_facts: false  # Do not gather facts at the start of the play
  vars:
    app_name: "website"
    app_port: 8080
  tasks:
    - name: Print application configuration
      ansible.builtin.debug:
        msg: "{{ app_name }} uses port {{ app_port }}"
```

Here, `vars` is a **mapping** defining variable names; `tasks` is a **sequence** of tasks. `{{ ... }}` is evaluated into a value by Jinja2 at the appropriate time. When a YAML value starts directly with `{{`, wrap the entire value in quotes as shown in the example so the YAML parser does not misinterpret the curly braces.

Avoid placing plaintext passwords, tokens, or secret keys in playbook `vars` committed to Git. Sensitive information should be managed via Ansible Vault or your organization's approved secrets mechanism.

## 3. Complete Structure of a Play

Within a play, `hosts` is the central keyword that identifies the host set. Other keywords control how Ansible handles those machines.

```yaml
---
- name: Manage web servers
  hosts: web
  become: true
  gather_facts: true
  vars:
    package_name: nginx
  tasks:
    - name: Ensure the web server package is installed
      ansible.builtin.package:
        name: "{{ package_name }}"
        state: present
```

This is an example that can **modify the system** when run against real machines: `package` installs the package if missing, and `become` requests privilege escalation. Do not run this example in production without confirming the inventory, execution privileges, and deployment procedure.

| Play Keyword | Role | Example Value |
| --- | --- | --- |
| `name` | Descriptive name of the play in logs. Recommended to clearly state intent. | `Manage web servers` |
| `hosts` | Host pattern selecting targets from inventory. | `web`, `all`, `web:&production` |
| `gather_facts` | Whether to automatically run fact gathering at the start of the play. | `true`/`false` |
| `remote_user` | Connection account name when not overridden by a higher-precedence variable. | `deploy` |
| `become` | Enables privilege switching/escalation for tasks in the play. | `true` |
| `become_user` | Target identity when escalating privileges. | `root` |
| `vars` | Declares variables scoped to the play. | `package_name: nginx` |
| `tasks` | Main task list of the play. | `- name: ...` |
| `handlers` | List of tasks notified by `notify`. | `- name: Restart nginx` |
| `pre_tasks`, `post_tasks` | Lists of tasks running before/after main tasks per Ansible execution rules. | `- name: ...` |
| `roles` | List of roles applied in the play. | `- company.webserver` |
| `serial` | Limits the number or percentage of hosts processed per batch. | `serial: 2` |

Not every play needs to declare all keywords. A simple play with `hosts` and `tasks` can be sufficient. `name` is not strictly mandatory in all cases, but **should be included** on both plays and tasks to make logs easier to follow.

### 3.1. How Do `hosts` and Inventory Work Together?

A play does not invent a list of machines on its own. It uses `hosts:` to select host names and groups from the inventory loaded by Ansible.

```ini
# inventory/hosts.ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db]
db01 ansible_host=192.0.2.21
```

With `hosts: web`, the play targets only `web01` and `web02`. `db01` is in the inventory but is not selected for that play. If you also pass `--limit web01`, the host set narrows down to `web01`.

Being selected **does not guarantee the connection will succeed**: Ansible still requires the right protocol, credentials, and module execution prerequisites. The IPs above belong to a documentation range; replace them with real addresses when building a lab.

### 3.2. Gathering Facts at the Start of a Play

By default, Ansible can gather facts about target hosts before processing the `tasks` list. Facts provide information about the operating system, networking, and other attributes for conditionals or templates.

```yaml
- name: Gather system information
  hosts: web
  gather_facts: true
  tasks:
    - name: Display operating system family
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

When operations do not depend on target host info or when running quick examples on the controller, you can set `gather_facts: false`. If fact gathering is disabled, do not assume `ansible_facts['os_family']` already exists: some facts may only appear if gathered explicitly or loaded from cache.

### 3.3. Play Context Applies Across Multiple Tasks

Keywords such as `become`, `remote_user`, or `vars` at the play level establish a shared context. You can override the corresponding **keywords** at the task level:

```yaml
- name: Execution privilege example
  hosts: web
  become: true
  tasks:
    - name: Read account name without privilege escalation
      ansible.builtin.command: id -un
      become: false
      changed_when: false

    - name: Read account name with privilege escalation
      ansible.builtin.command: id -un
      become: true
      changed_when: false
```

**Important limit to remember:** Ansible variables named like `ansible_become` can take higher precedence than the `become` keyword in a task. Therefore, when you need to be certain which privilege a task runs with, check both inventory/host vars and variables passed at runtime.

## 4. How Is a Task Written?

A task typically consists of `name` and **one primary Ansible action** (module or action plugin), along with parameters and optional control keywords.

```yaml
tasks:
  - name: Check configuration file
    ansible.builtin.stat:
      path: /etc/hosts
    register: hosts_file

  - name: Print check result
    ansible.builtin.debug:
      msg: "Exists: {{ hosts_file.stat.exists }}"
```

`ansible.builtin.stat` reads file metadata and stores the result in the `hosts_file` variable via `register`. The second task uses the registered variable to print the status. Both are in the `tasks` list, but each task invokes a different primary module.

### 4.1. Prefer Fully Qualified Collection Names (FQCN)

The name `ansible.builtin.stat` has the form:

```text
ansible.builtin.stat
|-----| |-----|
 namespace collection  module
```

An FQCN (*Fully Qualified Collection Name*) specifies exactly which collection a module belongs to. For modules built into Ansible, use the `ansible.builtin` prefix; for modules in other collections, names take the form `vendor.collection.module`. This convention makes code easier to read, easier to look up in documentation, and reduces ambiguity when multiple collections have modules with the same name.

Example:

```yaml
- name: Ensure application directory exists
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "0755"
```

In this example, `name` and `ansible.builtin.file` are **task keys**, while `path`, `state`, and `mode` are parameters of the `file` module. Quote `mode` to preserve the Unix permission numeric format; when executed for real, this module can create or modify the directory's permissions.

### 4.2. Common Task-Level Control Keywords

| Keyword | Used When | Example |
| --- | --- | --- |
| `when` | Run the task only when a conditional expression evaluates to true. | `when: enable_service` |
| `loop` | Iterate the task over a list of items. | `loop: ["nginx", "curl"]` |
| `register` | Save task output for subsequent tasks. | `register: command_result` |
| `changed_when` | Customize how Ansible determines the `changed` state. | `changed_when: false` |
| `failed_when` | Define the condition under which a task reports failure. | `failed_when: result.rc != 0` |
| `notify` | Send a notification to a handler when the task reports `changed`. | `notify: Restart nginx` |
| `tags` | Tag a task to select or skip via the CLI. | `tags: [config]` |
| `become` | Adjust privilege escalation for the task. | `become: true` |

Loop example that only prints messages without modifying the machine:

```yaml
tasks:
  - name: Print each service name
    ansible.builtin.debug:
      msg: "Service: {{ item }}"
    loop:
      - nginx
      - ssh
```

Conditional example:

```yaml
vars:
  enable_report: true
tasks:
  - name: Report when enabled
    ansible.builtin.debug:
      msg: "Reporting enabled"
    when: enable_report | bool
```

`when` is written as a **direct conditional expression**, normally without wrapping the entire expression in `{{ ... }}`. Conversely, when interpolating a variable's value into the `msg` string, use `{{ ... }}` as in the examples above.

### 4.3. Tasks and Idempotency

A key requirement in configuration management is **idempotency**: re-running an operation that declares a desired state should normally make no further changes if the state is already correct.

```yaml
- name: Ensure nginx package is present
  ansible.builtin.package:
    name: nginx
    state: present
```

The `package` module checks the package state and installs it only when needed. Meanwhile, `ansible.builtin.command` executes an arbitrary command and cannot automatically know whether that command modified the system; thus a `command` task defaults to reporting `changed` upon successful execution unless adjusted by appropriate conditions or settings.

For example, a read-only command can be declared as:

```yaml
- name: Check current account
  ansible.builtin.command: id -un
  register: effective_user
  changed_when: false
```

The `ok`/`changed`/`failed` status in task results is an important indicator of whether a playbook modified resources, though it also depends on how the module and task report status.

## 5. When a Playbook Has Multiple Plays

A playbook can orchestrate **multiple machine groups in stages**. For example, the first play checks web servers, and the second play checks database servers:

```yaml
---
- name: Check web servers
  hosts: web
  gather_facts: false
  tasks:
    - name: Print web host
      ansible.builtin.debug:
        msg: "WEB: {{ inventory_hostname }}"

- name: Check database servers
  hosts: db
  gather_facts: false
  tasks:
    - name: Print database host
      ansible.builtin.debug:
        msg: "DB: {{ inventory_hostname }}"
```

The `-` before `name: Check database servers` is at the **same indentation level** as the `-` of the first play, making them two independent plays. Each play has its own `hosts` and `tasks` list.

Ansible processes plays in **declared order**. Within each play, Ansible typically runs tasks in order across hosts, though it can process multiple hosts in parallel depending on strategy, `forks`, `serial`, and other settings. Never assume Ansible always completes every task on `web01` before moving on to `web02`.

If a host appears in multiple groups, it may participate in multiple plays if it matches each play's `hosts` pattern. Therefore, group names and patterns should be verified carefully, especially when the same playbook targets both production and staging.

**Distinction:** a YAML playbook file contains a list of plays; you cannot represent multiple plays by writing multiple `hosts:` keys inside the same mapping and expecting Ansible to run each section separately. To have multiple plays, you need separate `-` elements at the root level.

## 6. Other Lists Related to `tasks`

As playbooks grow, a play structure can include several task lists serving distinct purposes.

### 6.1. `pre_tasks` and `post_tasks`

`pre_tasks` declares preparatory tasks, `tasks` holds the main processing, and `post_tasks` holds final steps in the play sequence. When combined with roles, execution order is governed by Ansible's specific rules; handlers can be flushed at defined checkpoints in the play.

```yaml
- name: Web server management workflow
  hosts: web
  gather_facts: false
  pre_tasks:
    - name: Check before processing
      ansible.builtin.debug:
        msg: "Starting {{ inventory_hostname }}"

  tasks:
    - name: Main processing
      ansible.builtin.debug:
        msg: "Applying main work"

  post_tasks:
    - name: Notify after processing
      ansible.builtin.debug:
        msg: "Completed {{ inventory_hostname }}"
```

The example only prints messages so you can focus on observing the structure.

### 6.2. `handlers` and `notify`

A handler is a special task **notified** by another task and normally runs only when the notifying task reports `changed`. Classic pattern: when a service configuration file changes, restart the service.

```yaml
- name: Update web configuration
  hosts: web
  become: true
  tasks:
    - name: Update nginx file
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      notify: Restart nginx

  handlers:
    - name: Restart nginx
      ansible.builtin.service:
        name: nginx
        state: restarted
```

This is a deployment example that **modifies the system**, requiring the `templates/nginx.conf.j2` template, appropriate privileges, and the nginx service on the target host. `tasks` and `handlers` are two separate lists: handlers normally execute at Ansible's notification flush checkpoints rather than immediately at the `notify` line like a regular task. Multiple notifications to the same handler within one cycle are deduplicated by the handler mechanism.

### 6.3. `block`, `rescue`, and `always`

At the task level, `block` can contain **a nested list of tasks** to group conditions, privilege escalation, and error handling. `rescue` and `always` also contain task lists:

```yaml
tasks:
  - name: Task group example
    block:
      - name: Main work
        ansible.builtin.debug:
          msg: "Processing"
    rescue:
      - name: Report if a task in the block failed
        ansible.builtin.debug:
          msg: "Error investigation required"
    always:
      - name: Report after block
        ansible.builtin.debug:
          msg: "Block finished"
```

`rescue` handles failed tasks according to Ansible's block mechanism, and does not catch every error class such as unreachable hosts or YAML syntax errors. The example above produces no errors, so the `rescue` branch will not run.

## 7. Hands-On Lab: Writing and Running Your First Playbook on Localhost

This lab **does not require SSH to another machine** and does not modify the system. Prerequisites: a Linux/macOS control machine or compatible environment with `ansible-core`, an appropriate Python version, and a Bash/Zsh terminal.

### Step 1 — Create the lab directory

```bash
mkdir -p ~/ansible-playbook-lab
cd ~/ansible-playbook-lab
```

### Step 2 — Create `intro.yml`

```bash
cat > intro.yml <<'EOF'
---
- name: Get familiar with plays, tasks, and YAML
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    greeting: "Hello Ansible"
  tasks:
    - name: Print host name and message
      ansible.builtin.debug:
        msg: "{{ greeting }} from {{ inventory_hostname }}"

    - name: Check execution account
      ansible.builtin.command:
        argv:
          - id
          - -un
      register: active_account
      changed_when: false

    - name: Print the checked account name
      ansible.builtin.debug:
        msg: "Account: {{ active_account.stdout }}"
EOF
```

The three tasks have different roles: the first prints a Jinja2 variable; the second runs `id -un` on localhost and records the output in `active_account`; the final task uses that result to print the account name. `changed_when: false` is appropriate for a read-only check command. Because of `hosts: localhost`, `connection: local`, and `gather_facts: false`, the lab requires no external target hosts.

### Step 3 — Check syntax and targets before running

```bash
# The comma in 'localhost,' creates an inline inventory list with one host.
ansible-playbook -i 'localhost,' intro.yml --syntax-check

# See which hosts the play will select.
ansible-playbook -i 'localhost,' intro.yml --list-hosts

# View the statically listable tasks.
ansible-playbook -i 'localhost,' intro.yml --list-tasks
```

`--syntax-check` helps detect certain structural, YAML, and Ansible declaration errors before execution, but **does not prove** that connectivity, privileges, modules, or infrastructure state will be valid at runtime. `--list-hosts` verifies scope. `--list-tasks` lists tasks identifiable during parsing; tasks loaded dynamically via `include_tasks` may not appear completely in the static list.

### Step 4 — Run the playbook

```bash
ansible-playbook -i 'localhost,' intro.yml
```

Expected output displays `localhost` and the OS account running the Ansible process. At the end of the run, `PLAY RECAP` normally reports counters such as `ok`, `changed`, `unreachable`, `failed`, and `skipped`. For this example, all three tasks are observational, so `changed=0` is expected upon success.

### Step 5 — Controlled structural variations

Perform these three variations one at a time and observe the output before reverting:

1. Change `greeting` to `"Learning playbook structure"`; run again to see Jinja2 pick up the new value without modifying the task.
2. Add an `ansible.builtin.debug` task right after the first task, keeping the same indentation level as the other tasks; compare `--list-tasks` and `PLAY RECAP`.
3. Add a **second play** at the end of the file with `- name:` at the root level, `hosts: localhost`, `connection: local`, and one `debug` task. Run `--list-hosts` to see two independent plays.

## 8. Common Errors When Writing Playbooks

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `ERROR! Syntax Error while loading YAML` | Bad indentation, tabs used, missing `:`, unquoted string containing `:`. | Inspect YAML level by level (play → tasks → module → parameters) and run `--syntax-check`. |
| `A playbook must be a list of plays` or equivalent | Root of file is a mapping instead of a list of plays. | Add `-` before the first play's mapping. |
| `conflicting action statements` | A task declares two incompatible primary actions/modules. | Split into two independent tasks in the `tasks` list. |
| Task treated as a play key | Task `-` is misindented or `tasks:` is missing. | Move the task under `tasks:` at the same level as the other tasks. |
| `couldn't resolve module/action` | Wrong FQCN, missing collection, incompatible version, or misspelled module name. | Check `ansible-doc`, `ansible-galaxy collection list`, and collection paths. |
| `Could not match supplied host pattern` | `hosts` does not match any host/group name or wrong inventory. | Check `-i`, `ansible-inventory --graph`, and `--list-hosts`. |
| Undefined variable | Misspelled variable name, wrong scope, or using facts when `gather_facts: false`. | Declare the variable properly or explicitly gather required facts. |
| `command` task always reports `changed` | Module does not infer state changes from arbitrary commands. | Prefer state-declarative modules; use `changed_when` appropriately for read-only commands. |
| Play runs on more hosts than expected | `hosts: all`, overly broad group, or forgot `--limit`. | Verify scope with `--list-hosts` before making changes. |
| Handler does not run | No task notified the handler with `changed` status, or mismatched notification name. | Check `notify`–`handlers` mapping and task status. |

A classic structural mistake is writing:

```yaml
# WRONG: tasks is a mapping, not a list of tasks.
---
- hosts: localhost
  tasks:
    name: Print message
    ansible.builtin.debug:
      msg: "Hello"
```

Correct version:

```yaml
---
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Print message
      ansible.builtin.debug:
        msg: "Hello"
```

The difference lies in the `-` before `name` of the task. A task list is a strict structural requirement; editing the `msg` value will not fix a missing `-`.

## 9. Checking Playbooks Before Operating on Multiple Hosts

When moving from localhost examples to managing multiple hosts, validate in order from structure to impact:

1. **Syntax and parseability:** `ansible-playbook -i inventory/hosts.ini site.yml --syntax-check`.
2. **Host scope:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --list-hosts`.
3. **Task list:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --list-tasks`.
4. **Change simulation where modules support it:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --check --diff`.
5. **Execution in an authorized test environment:** run the real playbook, verify `PLAY RECAP` and service outcomes.

`--check` simulates expected changes, though support depends on each module; `--diff` can display sensitive configuration contents. Some tasks still require connecting to hosts, may depend on existing system state, or may behave differently from a real run. Therefore, verify specific module behavior and protect logs. If a playbook uses Ansible Vault or a secrets manager, supply secrets only through approved mechanisms.

These steps help catch inventory mistakes or misconfigured plays/tasks early. For production deployments, you also need SSH/`become` access controls, batch limits via `serial` where appropriate, an approval process, and a rollback plan.

## 10. Knowledge Self-Check

1. Why is the root element of a playbook a list even if the file contains only one play?
2. Within a play, how does `hosts` differ from `tasks`?
3. How do the `-` before a play's `name` and the `-` before a task's `name` differ in indentation?
4. In `ansible.builtin.copy:`, do the `src` and `dest` keys belong to the module or to the play?
5. If a single playbook needs to run separately on `web` and `db`, how can the YAML be structured?
6. How does `gather_facts: false` affect expressions referencing `ansible_facts`?
7. Why does a passing `--syntax-check` not guarantee a playbook will succeed in production?
8. When does `notify` typically cause a handler to run?

**Suggested Answers:** (1) Because Ansible models a playbook as a sequence of plays; (2) `hosts` selects scope while `tasks` lists operations; (3) the play is at root level while tasks are nested under `tasks:`; (4) they are module parameters; (5) two separate plays or an appropriate pattern depending on the goal; (6) facts may not have been gathered yet; (7) connectivity, privileges, and infrastructure state still matter; (8) when the notifying task reports `changed` and execution reaches a handler flush point.

## References

- [Ansible — Intro to playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Playbook syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Working with playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/index.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
