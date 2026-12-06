# Naming Plays and Tasks to Communicate Change Intent in Ansible

## 1. Why Are Play and Task Names Part of Automation Design?

When reading a playbook, operators need to understand **which systems are being affected, what state needs to be reached, and why the step exists**. When running a playbook, they also need to see which steps succeeded, which changed something, and which were skipped or failed. The `name` field on **plays** and **tasks** communicates this information directly in YAML code and in Ansible execution output.

In the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, learners build configuration automation skills across inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and pre-change checks. Clear naming is an ongoing habit: when playbooks run across many hosts, meaningful names in logs make it easier to review change scope, troubleshoot errors, and coordinate operations consistently.

Compare these two illustrative log lines:

```text
TASK [Run command] *******************************************
TASK [Verify Nginx configuration syntax before reloading] *******
```

The second line lets readers infer the task's purpose and place in the workflow. To know exactly what happens, you still have to inspect the module, parameters, conditions, and return state: names are **operational documentation**, not a substitute for program logic.

After this lesson, you will be able to:

1. Distinguish the meaning of `name` at the play, task, block, and handler levels.
2. Write names oriented toward **goals and desired state**, avoiding generic names such as "Run", "Task 1", or "Fix".
3. Write playbooks with readable output across many hosts, including tasks with loops and handlers.
4. Understand how task names interact with `--list-tasks`, `--step`, `--start-at-task`, and `ansible-lint`.
5. Review names in playbooks and roles to spot ambiguous scope, misleading implications, or exposed sensitive data.

## 2. Where Does the `name` Field Appear?

A **playbook** is typically an ordered list of **plays**. Each play targets a host set using `hosts`, then contains tasks and optionally handlers, `pre_tasks`, `post_tasks`, or roles. The `name` field can appear at multiple levels:

```yaml
---
- name: Maintain web server configuration in production          # Play name
  hosts: web_prod
  become: true
  tasks:
    - name: Ensure Nginx package is installed                     # Task name
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Perform configuration validation steps                # Block name
      block:
        - name: Verify Nginx configuration file syntax            # Task name inside block
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false
```

| Level | What Does `name` Describe? | During Execution Observation |
| --- | --- | --- |
| **Play** | Overall goal and target system group | Appears in the `PLAY [...]` banner; actual host set comes from `hosts` and inventory |
| **Task** | A specific desired state or operation to perform | Appears in `TASK [...]`; per-host results can be `ok`, `changed`, `failed`, `skipped`, etc. |
| **Block** | Shared goal of a group of tasks, especially with `rescue` or `always` | Helps code readability and clarifies intent of related steps; default logs mainly display inner task names |
| **Handler** | Reactive action triggered by `notify` after a change | Appears under `RUNNING HANDLER [...]` when the handler is triggered |

Ansible **allows omitting `name` at several levels**, but the official documentation recommends naming plays, tasks, and blocks for readability, maintainability, and debugging. `ansible-lint` also provides dedicated naming rules.

### Names Are Separate from Behavior-Controlling Fields

In this example:

```yaml
- name: Ensure Nginx package is installed
  ansible.builtin.apt:
    name: nginx
    state: present
```

The first `- name` is the human-readable task name; `name: nginx` is a parameter of the `ansible.builtin.apt` module specifying the **package name** to install. Although both keys are spelled `name`, they have **different roles and sit at different YAML levels**.

If you change the task name to "Remove Nginx" while leaving `state: present`, Ansible **still ensures the package is installed**. A task name does not replace execution conditions, modules, or parameters. Naming must always match actual behavior to avoid misleading operators.

## 3. A Good Name Answers Three Questions

Rather than describing an overly generic action, try building names with the formula:

**Desired-state verb + Target object + Important context or purpose**.

Examples:

- **Ensure Nginx is installed on web servers**.
- **Maintain NTP configuration according to organization time servers**.
- **Deploy application configuration file from approved template**.
- **Check Nginx syntax before reloading configuration**.

This is a **phrasing guideline**, not mandatory Ansible syntax. You do not need to force all three parts into every name if the context is already clear.

| Vague Name | Clearer Name | Reason |
| --- | --- | --- |
| `Setup` | `Ensure Nginx is installed on web servers` | States target object and expected state |
| `Copy file` | `Deploy reverse proxy configuration from template` | Clarifies what the file is for |
| `Run script` | `Verify data directory permissions before deployment` | Explains why it needs to run |
| `Update` | `Update Nginx connection limit setting` | Pinpoints which configuration changes |
| `Restart` | `Reload Nginx when configuration is updated` | Distinguishes reload from restart and its trigger |
| `Task 3` | `Ensure deploy service account exists` | Searchable in logs without opening the file |
| `Config` | `Maintain logging configuration for production web` | Indicates scope and configuration domain |

Task names should strike the right level of detail:

- **Too short:** "Install", "Configure", or "Fix" become indistinguishable when there are dozens of tasks.
- **Too long:** stuffing full paths, parameters, and technical context into the name clutters logs; details already belong in the module block.
- **Overpromising:** "Ensure application is completely secure" when the task only sets a file permission misleads readers about the guarantee provided.
- **Overly tied to implementation:** "Run apt install nginx command" describes the current tool; "Ensure Nginx package is installed" describes the desired state and remains accurate if the module changes.

### Choosing Consistent Verbs

| Verb / Phrase Group | Use When | Example |
| --- | --- | --- |
| **Ensure / Maintain** | Module checks and enforces a desired state, possibly making no changes on re-runs | `Ensure Nginx service is running` |
| **Deploy / Sync** | Delivering an artifact, file, or template to its destination | `Deploy application configuration from template` |
| **Check / Verify** | Task primarily reads or validates a condition | `Verify configuration syntax before reload` |
| **Create / Remove / Revoke** | Lifecycle operations that should be explicitly named | `Revoke expired operator account` |
| **Reload / Restart** | Handlers or service control tasks with a specific impact | `Reload Nginx after configuration file changes` |
| **Record / Notify** | Observational tasks that do not directly configure services | `Record deployed configuration version` |

**Distinguish state from action events:** with `ansible.builtin.service: state: started`, the name "Ensure service is running" is more accurate than "Restart service" because the module does not request a restart. Conversely, `state: restarted` actually triggers a restart even if the service is already running.

## 4. Naming at the Play Level

A play is an **orchestration unit**: it pairs an overall goal with a set of hosts and tasks. A play name should let readers recognize the stage, target, or expected outcome without inspecting every task.

Example of a multi-play deployment:

```yaml
---
- name: Prepare baseline configuration for production web servers
  hosts: web_prod
  become: true
  tasks:
    - name: Ensure Nginx package is installed
      ansible.builtin.package:
        name: nginx
        state: present

- name: Verify service status on production web servers
  hosts: web_prod
  gather_facts: false
  tasks:
    - name: Read Nginx service status to verify deployment
      ansible.builtin.command:
        cmd: systemctl is-active nginx
      changed_when: false
```

The example assumes managed nodes use systemd and have Nginx; the first play requires privileges to install packages, while the second runs a verification command. On other systems, substitute appropriate modules and checks. Naming a play "Verify..." helps log readers clearly distinguish **change stages** from **verification stages**.

Questions to ask before finalizing a play name:

1. Does this run target **web**, **database**, or the entire infrastructure?
2. Is this **initial setup**, **state maintenance**, **cutover**, or **verification**?
3. If there are multiple environments, does the name need to distinguish **production/staging**?
4. When plays run sequentially, do their names tell the story of the change progression?

A play name is still just **descriptive**; `hosts` and the inventory determine the actual machine set. A play named "Deploy production" with `hosts: all` will still target all hosts selected by the inventory and runtime limits. Always inspect the host pattern rather than trusting the name.

## 5. Complete Example: Playbook with Clear Purpose-Driven Names

Suppose an organization uses two Ubuntu hosts in the `web_prod` group; the control node has Ansible installed, SSH connectivity works, and the account has `sudo` privileges. This is an Nginx configuration example suitable for an authorized test environment.

Illustrative **`inventory.ini`**:

```ini
[web_prod]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

The `192.0.2.x` addresses are documentation IPs; replace them with real machine addresses if running for real. The example itself contains no private keys or passwords.

**`site.yml`:**

```yaml
---
- name: Maintain Nginx and shared HTTP configuration on production web
  hosts: web_prod
  become: true

  tasks:
    - name: Ensure Nginx package is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Ensure Nginx service is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Deploy HTTP request body size limit
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/30-request-size.conf
        content: |
          # Managed by Ansible
          client_max_body_size 10m;
        owner: root
        group: root
        mode: '0644'
      notify: Reload Nginx when HTTP configuration changes

  handlers:
    - name: Reload Nginx when HTTP configuration changes
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Analyzing how the names tell the change story:**

| Name | What the Operator Reads |
| --- | --- |
| `Maintain Nginx and shared HTTP configuration on production web` | Play targets production web servers to maintain the service and config |
| `Ensure Nginx package is installed` | Package may already exist; intent is `state: present`, not a forced reinstall |
| `Ensure Nginx service is running and enabled at boot` | Matches `state: started` and `enabled: true` |
| `Deploy HTTP request body size limit` | File write operation aimed at setting the request size limit |
| `Reload Nginx when HTTP configuration changes` | Handler reloads Nginx when notified because the task reported `changed` |

The handler is declared under `handlers`. The `copy` task uses `notify` with the handler's name. When the file does not change, `copy` normally reports `ok` and does not send a new notification to the handler. When the file changes, Ansible marks the handler to run; handlers run by default at the appropriate flush point of the play. This example calls **reload**, not restart, so the name accurately reflects `state: reloaded`.

Note that `content` in the example suits an Nginx directive placed in the `http` context via `conf.d` in standard packages. With other Nginx layouts, verify which files are included and run a syntax check before deploying to a live system. Use `template` instead of `copy` when content includes Jinja2 variables; the naming goal remains the same.

### How Do Names Appear in Output?

Some lines **illustrating the format** of the output:

```text
PLAY [Maintain Nginx and shared HTTP configuration on production web] ***

TASK [Ensure Nginx package is installed] ***********************
ok: [web01]
changed: [web02]

TASK [Deploy HTTP request body size limit] *********************
changed: [web01]
ok: [web02]

RUNNING HANDLER [Reload Nginx when HTTP configuration changes] **
changed: [web01]
```

The `ok` and `changed` values in the example are solely for reading log structure; real results depend on each host's state and Ansible version. Consistent names make it quick to correlate each output line with the task in source code.

## 6. Rewriting Vague Tasks into State-Expressing Tasks

### 6.1. Before: Names Only Say "Do Something"

```yaml
---
- hosts: web_prod
  become: true
  tasks:
    - name: Setup
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Service
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

The play has no name. Both tasks are syntactically valid, but their `name` fields reveal neither the package nor the service state, making logs hard to distinguish when a playbook manages many packages and services.

### 6.2. After: Names Match Behavior and Intent

```yaml
---
- name: Provision and maintain Nginx on production web
  hosts: web_prod
  become: true
  tasks:
    - name: Ensure Nginx package is present on web hosts
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Ensure Nginx is running and enabled on boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

In the updated version, the module logic is unchanged; only naming is improved to clarify the **overall goal** and **each step's state**. If you want to change actual behavior, modify the corresponding module or parameters and test separately.

## 7. Naming Loops: One Task, Many Targets

A task using `loop` can apply to many items. If the name is just a generic "Create group", log readers cannot tell which target is being processed. Two complementary techniques help:

1. Name the task to describe the goal of the **entire loop**.
2. Use `loop_control.label` to keep output concise for **each item** in the logs.

Example:

```yaml
- name: Ensure service groups exist with required GIDs
  ansible.builtin.group:
    name: "{{ item.name }}"
    gid: "{{ item.gid }}"
    state: present
  loop:
    - name: appsvc
      gid: 2501
    - name: monitor
      gid: 2502
  loop_control:
    label: "{{ item.name }}"
```

In the output, the task name states the general intent; the label displays `appsvc` or `monitor` instead of dumping the entire mapping. Use the FQCN `ansible.builtin.group` so the exact module being called is clear. The example requires a Linux/Unix environment supporting the group management module and appropriate privileges.

You can also place a variable at the end of a task name:

```yaml
- name: Ensure application package is present - {{ item }}
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop:
    - curl
    - git
```

However, **a static name combined with `loop_control.label` is usually more reliable** when looking up tasks in logs, automation tools, or `--start-at-task`. Ansible Lint's `name[template]` rule recommends that if you must use a Jinja2 expression in a name, place the template part at the **end of the name** and preserve a static prefix identifying the task; still be cautious because in some situations names cannot be rendered during static analysis or execution.

**Security note:** `loop_control.label` only shortens output; it is **not** a mechanism for hiding secrets. If an item contains a password/token or the module handles secrets, consider `no_log: true` and an appropriate logging policy. Never embed secrets in `name`, as names can be stored in logs and execution reports.

## 8. Naming `block`, `rescue`, and `always`: Explaining Error-Handling Flows

When a workflow has multiple steps or error-handling paths, naming the block and its inner tasks helps operators understand the intent of each branch.

```yaml
- name: Validate Nginx configuration with clear error reporting
  block:
    - name: Verify Nginx configuration syntax
      ansible.builtin.command:
        cmd: nginx -t
      changed_when: false

    - name: Record valid syntax status
      ansible.builtin.debug:
        msg: "Nginx configuration is valid"

  rescue:
    - name: Report Nginx configuration failed syntax check
      ansible.builtin.debug:
        msg: "Inspect Nginx logs and fix configuration before reloading"

    - name: Fail play on host with invalid Nginx configuration
      ansible.builtin.fail:
        msg: "Nginx syntax check failed"

  always:
    - name: Record completion of configuration verification step
      ansible.builtin.debug:
        msg: "Finished verification step on host"
```

In the example, `command` uses `changed_when: false` because the purpose is checking without modifying configuration. The `rescue` branch triggers when a handleable task failure occurs inside `block`; do not expect `rescue` to catch connection failures or playbook syntax errors. The `always` section runs after success or failure according to Ansible's block semantics. The snippet assumes Nginx is present and should not replace real deployment verification workflows.

The block name expresses the **workflow goal**, inner task names specify **each step's behavior**, and the `fail` task ensures the play still reports failure rather than accidentally masking an error.

## 9. Naming Handlers, `include_tasks`, `import_tasks`, and Roles

### 9.1. Handler Names Tied to `notify`

Handler names are commonly used as identifiers in `notify`, so renaming a handler requires checking all references. A generic handler name like `Restart service` can collide when multiple roles provide handlers. Within a play, handler names should be clear and unique.

```yaml
tasks:
  - name: Deploy application configuration file from template
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/myapp/app.conf
      mode: '0644'
    notify: app_configuration_changed

handlers:
  - name: Restart myapp service after configuration changes
    listen: app_configuration_changed
    ansible.builtin.service:
      name: myapp
      state: restarted
```

This snippet illustrates syntax and requires `app.conf.j2` and the `myapp` service in a real environment. `listen` defines a **topic** for notifications, allowing tasks to send `notify: app_configuration_changed` without referencing the handler's display name directly. This is convenient when rewording handler display names. Topic names in `listen` must be distinct enough that other roles do not notify them by mistake; topics are not Jinja2 variables. A handler can be notified multiple times, yet typically executes once at the corresponding flush checkpoint.

### 9.2. File-Loading and Role Tasks Need Names Too

As playbooks grow, work is split into `tasks/*.yml` or roles. The step invoking those components needs a name expressing its purpose:

```yaml
- name: Apply SSH configuration tasks per system policy
  ansible.builtin.import_tasks: tasks/ssh-policy.yml

- name: Load application health check tasks when requested
  ansible.builtin.include_tasks: tasks/app-health.yml
  when: run_app_health_checks | default(false) | bool
```

`tasks/ssh-policy.yml` and `tasks/app-health.yml` are **hypothetical files**; Ansible does not create them automatically. Tasks inside each file still need their own `name`, such as "Ensure only allowed SSH protocols are enabled" or "Check application HTTP health endpoint".

`import_tasks` processes content statically when parsing the playbook, whereas `include_tasks` loads content dynamically at runtime. This affects pre-run task listing and `--start-at-task`: tasks inside dynamic `include_*` files cannot be targeted directly as starting points with `--start-at-task` in the same way static tasks can.

When organizing multiple roles such as `nginx`, `hardening`, and `monitoring`, task names should state both the **function** and the **target** to avoid dozens of identical "Copy file" lines. You can use prefixes like "Nginx | ..." or "SSH | ..." in large projects where roles have similar task names; keep conventions consistent and avoid adding long prefixes purely for decoration.

## 10. How Names Aid Debugging and Change Control

After creating the inventory and playbook files, the following commands run on the **control node**:

```bash
# Verify playbook syntax without executing tasks
ansible-playbook -i inventory.ini site.yml --syntax-check

# Check which hosts are actually selected by each play
ansible-playbook -i inventory.ini site.yml --list-hosts

# List statically identifiable tasks before running
ansible-playbook -i inventory.ini site.yml --list-tasks

# Preview predictable changes; show diff if module supports it
ansible-playbook -i inventory.ini site.yml --check --diff

# Run interactively, prompting before each task (when actually operating on hosts)
ansible-playbook -i inventory.ini site.yml --step

# Start from a static task with a matching name
ansible-playbook -i inventory.ini site.yml \
  --start-at-task "Deploy HTTP request body size limit"
```

`--list-tasks` does not execute modules and is useful for quickly reviewing task names Ansible can identify before execution; tasks loaded dynamically via `include_tasks` may not appear completely. `--step` requires interactive confirmation before each step. `--start-at-task` lets you resume from a known task, though skipping earlier tasks can omit prerequisites, and the option does not work for tasks inside dynamic includes. Understand system state before using it in production.

In particular, **`--syntax-check` does not verify that target hosts are reachable or meet requirements**, and `--check` simulates only to the extent supported by each module. Good names improve reviewability, but do not replace functional testing, idempotency checks, access control, or impact assessment.

### Using `ansible-lint` to Check Names

If `ansible-lint` is installed in your development environment or CI, you can run:

```bash
ansible-lint site.yml
```

The `name` rule group in `ansible-lint` can detect:

| Rule | Issue Detected |
| --- | --- |
| `name[missing]` | Task without a name |
| `name[play]` | Play without a name |
| `name[casing]` | Name does not follow capitalization conventions |
| `name[unique]` | Duplicate task names within a play |
| `name[template]` | Jinja2 expression positioned where it hinders task identification; place at the end if needed |
| `name[prefix]` | Prefix convention for tasks in included files, an **optional** rule when enabled |

Exact error behavior and which rules are enabled by default depend on the `ansible-lint` version and configuration. `ansible-lint` is a separate tool, **not a subcommand or flag of `ansible-playbook`**; if it is not installed, it cannot be run directly.

Duplicate names do not necessarily break Ansible execution in every case, but they make log searching, pinpointing failed tasks, and using `--start-at-task` harder. For handlers, duplicate names can also cause one handler to shadow another within the same scope.

## 11. Keeping Names Stable, Complete, and Safe

### Consistent Project Conventions

Choose one language for most play/task names in each project (e.g., Vietnamese for local study materials or English for international operations teams) and a fairly consistent grammatical style. Names can use accented Unicode characters since YAML supports Unicode; ensure terminals, callbacks, and logging systems render UTF-8 properly.

Prefer names that remain **stable across runs**. Names containing timestamps, temporary IDs, or variable values unavailable during playbook parsing make log lookup harder. When a task processes multiple items, a static name paired with `loop_control.label` is usually more helpful than a name changing on every item.

### Never Put Secrets in Names

```yaml
# Avoid: password value could be rendered in task names/logs
- name: Update password to {{ database_password }}
  ansible.builtin.debug:
    msg: "Do not use this pattern in real code"

# Prefer: name describes intent without exposing the secret
- name: Update database service account password
  ansible.builtin.debug:
    msg: "Naming illustration; real tasks require a password management module"
  no_log: true
```

The second example only illustrates **naming conventions**; `debug` does not change passwords. In real deployments, use dedicated modules, Vault, or a secrets manager to handle credentials and restrict log access. `no_log: true` limits exposure of task parameters and results, but **does not make names, playbooks, or logging systems safe places to store passwords**.

### Do Not Let Names Substitute for Technical Controls

- **`name`:** documents intent for readers and log identification.
- **`tags`:** selects task subsets via `--tags` or `--skip-tags`.
- **`when`:** decides whether a task runs on a given host or iteration.
- **`notify`:** triggers a handler when a task reports `changed`.
- **`register`:** saves results for later tasks.
- **`changed_when` / `failed_when`:** adjusts how Ansible interprets outcomes.

For example, a task named "Run only on production" **does not enforce a condition by itself**. You must select the right `hosts` or add an appropriate `when` condition, then verify the host set. If a name says "Makes no changes" while the module makes modifications without conditions preventing them, the name is misleading.

## 12. Name Review Checklist Before Merging Playbooks to CI

| Review Question | Acceptance Criterion |
| --- | --- |
| Does every play have a name? | Name conveys the main objective and necessary context or scope |
| Does every significant task have a name? | Name expresses an observable action/state, not "Step 1" |
| Do names match modules/parameters? | `state: started` is not called "restart"; `state: absent` says "remove/delete" |
| Can two similar tasks be told apart? | Avoid duplicate or overly generic names within the same play/role |
| Are loops readable in logs? | Use `loop_control.label` appropriately without printing large structures |
| Are handler names stable and consistent with `notify`/`listen`? | Renaming does not break notification links |
| Are secrets or sensitive data exposed? | No tokens, passwords, or private keys in names, labels, or logs |
| Have verification commands been run? | `--syntax-check`, `--list-hosts`, `--list-tasks`, and lint if available |

## 13. Exercise: From Generic Names to Operationally Valuable Names

Suppose you are tasked with revising the following playbook (a **name-review exercise** only; no need to run it on a real machine):

```yaml
---
- hosts: app
  become: true
  tasks:
    - name: Do stuff
      ansible.builtin.file:
        path: /var/log/myapp
        state: directory
        owner: myapp
        group: myapp
        mode: '0750'

    - name: Copy
      ansible.builtin.copy:
        src: files/myapp.conf
        dest: /etc/myapp/myapp.conf
        mode: '0640'
      notify: Restart

  handlers:
    - name: Restart
      ansible.builtin.service:
        name: myapp
        state: restarted
```

Your tasks:

1. Name the play to express **maintaining application directory permissions and configuration** on the `app` group.
2. Rename both tasks to state their target state: **log directory with required owner/permissions**, and **application configuration file deployed**.
3. Rename the handler to "Restart myapp service when configuration changes" and update the corresponding `notify`; or use a stable `listen` topic.
4. Add a task that reads service status without falsely reporting a change, named "Check myapp service status after deployment".
5. Run `--syntax-check` and `--list-tasks` if an Ansible environment is available, comparing expected before/after logs for step distinguishability.

A sample solution for the three main names could be:

```yaml
# Lines illustrating the name attribute at the right configuration levels
- name: Ensure myapp log directory has standard owner and permissions
- name: Deploy approved myapp configuration file
- name: Restart myapp service when configuration file changes
```

These three lines are a **naming outline**, not complete runnable tasks; place each `- name` line into the corresponding task/handler from the earlier example while keeping valid modules and parameters.

**Completion criterion:** someone who did not write the playbook can read the list of play/task names, accurately state the change intent and verification steps, and locate where to look if a task fails—while still cross-checking names against modules and conditions to spot inaccurate descriptions.

## Official References

- [Ansible — General tips: Always name plays, tasks, and blocks](https://docs.ansible.com/projects/ansible/latest/user_guide/playbooks_best_practices.html): guidance on readable names for debugging.
- [Ansible — Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): playbook/play/task structure and execution output examples.
- [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): definitions of `name`, `notify`, `when`, `tags`, and other keywords.
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): using `loop_control.label` to keep loop output concise.
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, `listen`, and handler naming.
- [Ansible — Executing playbooks for troubleshooting](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_startnstep.html): `--start-at-task`, `--step`, and limitations with dynamic includes.
- [Ansible Lint — Rule name](https://docs.ansible.com/projects/lint/rules/name/): checking completeness, formatting, uniqueness, and Jinja2 in names.
