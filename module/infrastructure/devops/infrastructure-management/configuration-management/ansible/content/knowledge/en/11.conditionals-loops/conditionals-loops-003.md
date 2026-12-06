# Branching by Facts, Host Groups, and Task Results in Ansible

## Learning Objectives

After this lesson, you can:

- Explain how **`when`** lets a playbook select tasks matching real conditions rather than running every operation on every machine.
- Branch on OS **facts**, versions, package managers, and verified conditions.
- Use **`group_names`**, **`groups`**, and **`inventory_hostname`** to distinguish web, worker, or canary deployment hosts.
- Use **`register`** to read task results, inspect `rc`, `stdout`, `changed`, `failed`, `skipped`, and drive subsequent actions.
- Combine conditionals with **`loop`**, understand per-item condition evaluation, and handle loop results.
- Verify scope and perform controlled dry runs before applying changes across multiple machines with Ansible.

## 1. Why Branch in a Playbook?

A DevOps system may use the same Ansible repository to manage many machines: Ubuntu web servers, RHEL web servers, and worker servers that do not need Nginx. These machines can share the same inventory, connection, module, and role approach, yet not every task suits every host.

For example, an operator wants to:

1. Install Nginx using **APT** if the web server belongs to the Debian family.
2. Install Nginx using **DNF** if the web server belongs to the Red Hat family with an appropriate repository.
3. Leave Nginx untouched on worker machines.
4. Validate the Nginx configuration after installation and **only proceed** if the check command succeeds.
5. Prefer testing changes on a **canary** group before rolling out to all web servers.

Creating a separate playbook for every combination of OS, group, and state leads to duplicated logic and hard-to-maintain projects. **Conditional branching** keeps a unified configuration management flow while deciding which tasks run based on data provided at execution time.

```mermaid
flowchart TD
    A["Playbook selects hosts from inventory"] --> B["Gather facts if needed"]
    B --> C{"Host in web group?"}
    C -->|"No"| D["Skip web configuration tasks"]
    C -->|"Yes"| E{"OS family?"}
    E -->|"Debian"| F["Manage package via apt"]
    E -->|"RedHat"| G["Manage package via dnf"]
    F --> H["Validate configuration"]
    G --> H
    H --> I{"Validation result valid?"}
    I -->|"Yes"| J["Manage service"]
    I -->|"No"| K["Fail and stop rollout"]
```

Ansible evaluates conditionals **per host** in the task's context. Two hosts in the same play can have different outcomes: `web-ubuntu-01` runs the APT task, while `web-rhel-01` skips the APT task and runs the DNF task. Conditionals do not alter the host set selected by `hosts:`; they determine which tasks execute on each selected host.

## 2. Principles for Writing Conditions with `when`

In a task, add the `when` key with a conditional expression:

```yaml
- name: Install Nginx on Debian machines
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
  when: ansible_facts['os_family'] == 'Debian'
```

Here, Ansible **does not run the task** on hosts whose `os_family` is not `Debian`. Skipped tasks typically appear with status `skipped`.

**Important:** `when` takes a **direct Jinja2 expression**—do not wrap it in `{{ ... }}`.

```yaml
# Correct:
when: ansible_facts['os_family'] == 'Debian'

# Discouraged:
when: "{{ ansible_facts['os_family'] == 'Debian' }}"
```

`{{ ... }}` is appropriate when **interpolating values** into strings or parameters, such as `msg: "Host {{ inventory_hostname }}"`. Conditions in `when`, `failed_when`, `changed_when`, and `until` are normally evaluated as direct expressions.

### 2.1. AND Conditions as a List

When a task should run only if the host belongs to the `web` group **and** the OS belongs to the Debian family:

```yaml
- name: Install Nginx for Debian web servers
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'Debian'
```

A list under `when` means **AND**: every expression must be true. Putting each condition on its own line makes reviews and troubleshooting easier than a long single-line expression.

### 2.2. OR Conditions and Grouping Expressions

When you want a task to run for two test environments `dev` and `staging`:

```yaml
- name: Notify when in non-production environment
  ansible.builtin.debug:
    msg: "Test environment: {{ deployment_environment }}"
  when: deployment_environment in ['dev', 'staging']
```

Or write `or` explicitly:

```yaml
when: deployment_environment == 'dev' or deployment_environment == 'staging'
```

For complex conditions, use parentheses to prevent misunderstanding:

```yaml
when: >
  ('web' in group_names)
  and (deployment_environment in ['dev', 'staging'])
  and (app_enabled | bool)
```

Do not write a list of `when` lines assuming it means OR: items in a list are joined with AND. Choose `in`, `and`, `or`, or `not` according to the intended logic.

### 2.3. Missing Variables and Boolean Variables

If a value is optional, you can use the `default` filter:

```yaml
- name: Run optional step when enabled
  ansible.builtin.debug:
    msg: "Optional step enabled"
  when: enable_optional_step | default(false) | bool
```

`default(false)` prevents errors when `enable_optional_step` is undefined. `bool` interprets boolean values from sources supported by Ansible, though it is not a comprehensive input validation check.

If a variable is mandatory, silently defaulting to `false` can hide misconfiguration. In that case, use `ansible.builtin.assert` to verify the variable, type, and value range before running high-impact tasks.

## 3. Branching by Operating System Facts

**Facts** are data Ansible collects or receives from fact sources, such as OS family, distribution name, architecture, memory, network interfaces, and package manager.

Normally, a play with `gather_facts: true` (the default for many standard Linux plays) runs fact gathering before tasks:

```yaml
---
- name: View operating system info
  hosts: all
  gather_facts: true
  tasks:
    - name: Display OS family and distribution
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          family={{ ansible_facts['os_family'] }},
          distro={{ ansible_facts['distribution'] }}
```

On Ubuntu, `ansible_facts['os_family']` is typically `Debian`; on RHEL, it is typically `RedHat`. Conditions based on **actual facts of the managed node** are better than guessing from hostnames like `web-ubuntu-01`.

### 3.1. Distinguishing `os_family` and `distribution`

| Fact | Meaning | Example |
| --- | --- | --- |
| `ansible_facts['os_family']` | OS family | `Debian`, `RedHat` |
| `ansible_facts['distribution']` | Distribution name | `Ubuntu`, `Debian`, `RedHat`, `Rocky` |
| `ansible_facts['distribution_major_version']` | Major distro version | `22`, `9` depending on system |
| `ansible_facts['pkg_mgr']` | Package manager detected by Ansible | `apt`, `dnf` in appropriate environments |

Example selecting a task specifically when the distribution is Ubuntu:

```yaml
- name: Task applicable only to Ubuntu
  ansible.builtin.debug:
    msg: "Machine runs Ubuntu"
  when: ansible_facts['distribution'] == 'Ubuntu'
```

If the goal is sharing a task across Ubuntu and Debian, checking `os_family == 'Debian'` is usually more appropriate than listing every distribution. Conversely, if configuration depends on a specific version, `os_family` alone is too broad.

### 3.2. Example Branching Between APT and DNF

```yaml
- name: Ensure Nginx is installed on Debian web servers
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'Debian'

- name: Ensure Nginx is installed on Red Hat web servers
  ansible.builtin.dnf:
    name: nginx
    state: present
  become: true
  when:
    - "'web' in group_names"
    - ansible_facts['os_family'] == 'RedHat'
```

This example requires Python suitable for the modules, elevated privileges, and package repositories providing `nginx`. On RHEL or compatible distributions, package names/repositories can depend on the distribution and repository setup; **having the `RedHat` fact does not guarantee the package can be installed**. In many cases where module-specific options are unnecessary, `ansible.builtin.package` can reduce branching by using the appropriate package manager.

### 3.3. What If Facts Are Not Gathered?

When `gather_facts: false`, do not assume fields such as `ansible_facts['os_family']` exist. Some environments use fact caching or other fact sources, but this must be explicitly configured.

If facts are needed only from a later step, you can invoke:

```yaml
- name: Gather facts when needed
  ansible.builtin.setup:

- name: Identify OS family
  ansible.builtin.debug:
    msg: "{{ ansible_facts['os_family'] }}"
```

In a play using `gather_facts: false`, the `setup` task must run **before** tasks consuming OS facts. On minimal Linux machines lacking Python, you must bootstrap the interpreter first; `setup` is itself a Python module and cannot run on a machine without a compatible runtime.

### 3.4. Do Not Use Conditionals to Hide Unsupported Operating Systems

If a role only supports Debian/RedHat, it is better to stop explicitly on out-of-scope hosts:

```yaml
- name: Block unsupported OS for web servers
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Web role does not support this host's OS family"
  when: "'web' in group_names"
```

If you only write the two APT/DNF tasks and skip everything else, the playbook could finish without configuring anything on hosts outside those two OS families. An `assert` step turns a support-scope error into a clear message instead of "succeeding while doing nothing."

## 4. Branching by Inventory Groups

A host can belong to multiple groups simultaneously, such as:

- `web` indicating the machine's function.
- `production` indicating the environment.
- `canary` indicating an early test rollout batch.

Ansible provides these key variables:

| Variable | Meaning |
| --- | --- |
| `group_names` | List of group names of which the **current host** is a member; usually excludes the special `all` group |
| `groups` | Dictionary mapping **group name → list of hostnames** in inventory |
| `inventory_hostname` | Logical name of the current host in inventory, which may differ from `ansible_host` |

### 4.1. Checking Membership via `group_names`

```yaml
- name: Only process web nodes
  ansible.builtin.debug:
    msg: "I belong to the web group"
  when: "'web' in group_names"
```

This condition can be used in a play targeting `hosts: all`, though a play meant solely for web servers should typically use `hosts: web` to **narrow scope from the start**. `when` is not a substitute for targeting the right machines.

### 4.2. Checking Membership via `groups`

To mark canary machines:

```yaml
- name: Notify on canary host
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} is in the canary batch"
  when: inventory_hostname in groups.get('canary', [])
```

`groups.get('canary', [])` returns an empty list if the inventory has no `canary` group, avoiding an error when accessing `groups['canary']` if the group does not exist. For a required group, **verify that the group exists** rather than always defaulting to empty and silently skipping.

Distinguishing example:

```yaml
- name: Verify inventory has canary group when rollout requires it
  ansible.builtin.assert:
    that:
      - "'canary' in groups"
      - groups['canary'] | length > 0
    fail_msg: "No valid canary group available for test rollout"
```

This task is useful when a workflow strictly requires a canary group. If multiple hosts run `assert` together, each host checks the inventory Ansible loaded; in pipelines you can structure this as a check play on the control node or use `run_once` when appropriate, provided you understand each play's context.

### 4.3. Distinguishing Host Groups from Facts

`group_names` and `groups` come from the inventory Ansible loads; they **do not require running `setup`** just to know group membership. By contrast, `ansible_facts['os_family']` relies on data collected from the host or existing fact sources.

With dynamic inventories (cloud plugins, CMDB scripts), groups may be generated from tags or metadata. When tags change, the host set and `group_names` can change on the next inventory load. Before deploying, use `ansible-inventory --graph` and `ansible-playbook --list-hosts` to inspect the actual scope.

**Security note:** Group names are metadata for organization and conditions; they do not by themselves constitute an authorization mechanism. Who may edit inventory/tags, who receives credentials, and which hosts can be connected to must still be managed separately.

## 5. Branching by Task Results with `register`

In addition to facts and inventory, Ansible can use **the result of an earlier task** to decide a later task. Use `register` to save the result object:

```yaml
- name: Check whether Nginx config file exists
  ansible.builtin.stat:
    path: /etc/nginx/nginx.conf
  register: nginx_config_stat

- name: Notify when configuration is found
  ansible.builtin.debug:
    msg: "Found /etc/nginx/nginx.conf"
  when: nginx_config_stat.stat.exists | default(false)
```

`stat` is a metadata-reading module; its output lies in `nginx_config_stat.stat`. The second task runs only if `exists` is true, with a fallback of false in case the data is missing as unexpected.

### 5.1. Common Result Fields

| Field or Test | When Useful | Notes |
| --- | --- | --- |
| `result.changed` | Know if the module reported a change | Not all changes are detected by every module; depends on module semantics |
| `result.failed` | Know if the task was marked failed | A failed task normally stops further tasks on that host unless handled |
| `result.skipped` | Know if the task was skipped | A skipped task may lack output keys like `rc` |
| `result.rc` | Command exit code (e.g., `command`/`shell`) | Not present on all modules |
| `result.stdout` / `stderr` | Standard output / error output of a command | May contain sensitive data |
| `result.results` | Per-item results in a `loop` task | Not present on non-loop tasks |
| `result is changed` | Check if Ansible reported changed state | Ansible provides dedicated tests for results |
| `result is failed` / `is skipped` / `is succeeded` | Branch by result status | Check skipped branch separately before reading task-specific data |

Do not use `result.rc == 0` for every module type, because `apt`, `file`, or `stat` do not necessarily return `rc`. Choose fields based on **the module's return contract**.

### 5.2. Example Using `changed` to Trigger Next Steps

```yaml
- name: Place demo configuration content
  ansible.builtin.copy:
    content: "environment=dev\n"
    dest: /tmp/ansible-branch-demo.conf
    mode: "0644"
  register: copied_config

- name: Note when content changed
  ansible.builtin.debug:
    msg: "Demo configuration just changed"
  when: copied_config is changed
```

The `copy` module typically reports `changed` when the target file's content or attributes differ from the requested state. A subsequent run with identical data may report `ok`, so the debug task runs only when Ansible detects a change.

If the real goal is **reloading a service when config changes**, playbooks should prefer `notify` and **handlers** instead of scattering `when: copied_config is changed` conditions:

```yaml
tasks:
  - name: Update Nginx configuration
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
      mode: "0644"
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

This is **an illustrative snippet inside a play**; to run it, place `tasks`/`handlers` inside a play with `hosts`, provide a valid template, and validate Nginx syntax before reloading. Handlers deduplicate notifications, making them ideal when multiple tasks modify files and only a single reload is needed.

### 5.3. A Validation Command Result Can Fail

Suppose you want to run `nginx -t` to validate config, yet need to **capture the exit code and emit a clear message yourself**:

```yaml
- name: Check Nginx syntax and save result for evaluation
  ansible.builtin.command:
    argv:
      - /usr/sbin/nginx
      - -t
  register: nginx_validation
  changed_when: false
  failed_when: false

- name: Block when Nginx configuration is invalid
  ansible.builtin.assert:
    that:
      - nginx_validation.rc == 0
    fail_msg: "nginx -t failed; fix configuration before continuing"
```

Key points:

1. `command` returns `rc`, `stdout`, `stderr`; exit code `0` normally indicates success.
2. `changed_when: false` states that the read-only check should not report changes. If a command has side effects, do not set false merely to make output look clean.
3. `failed_when: false` retains the result so the subsequent `assert` task can evaluate the exit code. **It does not make an invalid config valid**; a follow-up assert/fail step is required to stop the pipeline when the result is invalid.
4. The example assumes Nginx is installed, `/usr/sbin/nginx` is the right path, and the check command is permitted to run. If the machine lacks Nginx, block earlier or apply an appropriate condition.

**Do not confuse result status with `rc`.** With `failed_when: false`, Ansible may mark the task successful even when `nginx_validation.rc` is non-zero. Hence checking `nginx_validation is succeeded` here **does not replace** verifying `rc == 0`.

### 5.4. A Skipped Task May Lack Expected Result Fields

Example:

```yaml
- name: Check Nginx only on web machines
  ansible.builtin.command:
    argv:
      - /usr/sbin/nginx
      - -t
  changed_when: false
  register: nginx_probe
  when: "'web' in group_names"

- name: Print result when command actually succeeded
  ansible.builtin.debug:
    msg: "Nginx syntax check succeeded"
  when:
    - nginx_probe is defined
    - not (nginx_probe is skipped)
    - nginx_probe.rc == 0
```

For hosts outside the `web` group, the check task is skipped and the result may not have an `rc` key. The second condition prevents reading `rc` when the command did not run. Using multi-line `when` also clarifies check order and safe intent.

If a check command fails normally without `failed_when: false` or error handling, Ansible usually halts subsequent tasks on that host; the trailing `debug` will not run. This is the **right behavior to halt a workflow on error**—do not disable failure flags by default.

## 6. Conditionals in Loops

The topic of "conditionals and loops" often appears when managing multiple files, users, or packages. `loop` gives Ansible a list of items; `item` is the variable representing the current element.

### 6.1. Selecting Items in `loop` with `when`

Suppose you want to create directories marked `enabled: true`:

```yaml
- name: Create only enabled directories
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    mode: "0755"
  loop:
    - path: /tmp/ansible-demo/logs
      enabled: true
    - path: /tmp/ansible-demo/archive
      enabled: false
    - path: /tmp/ansible-demo/cache
      enabled: true
  loop_control:
    label: "{{ item.path }}"
  when: item.enabled | bool
```

**`when` is evaluated for each item in the loop.** In this example, `logs` and `cache` can be created, while `archive` is skipped. Since the paths share the parent directory `/tmp/ansible-demo`, with `state=directory` Ansible can create parent directories as needed, subject to permissions and filesystem state.

`loop_control.label` keeps output readable when each `item` is a long dictionary. It **does not automatically mask sensitive data**; if items contain passwords or tokens, consider `no_log: true` and logging policies.

### 6.2. Looped Task Results Live in `results`

Example checking two configuration files:

```yaml
- name: Read status of configuration files
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/nginx/nginx.conf
    - /etc/nginx/mime.types
  register: config_checks
  loop_control:
    label: "{{ item }}"

- name: Report missing configuration files
  ansible.builtin.debug:
    msg: "Missing file {{ item.item }}"
  loop: "{{ config_checks.results | default([]) }}"
  loop_control:
    label: "{{ item.item }}"
  when:
    - not (item is skipped)
    - not (item.stat.exists | default(false))
```

In the first task, each iteration has its `item` and corresponding `stat`; `register` collects them into `config_checks.results`. The second task loops over **those results**, so `item.item` is the original path checked by `stat`.

To use this pattern in a play targeting all host groups, add the `web` group condition to both the `stat` task and the reporting task; if the first task is skipped, result items may lack `stat`. Checking `not (item is skipped)` prevents reading as if the module ran, though you still need appropriate branching per host.

If a file is **strictly required** to exist, `debug` only informs and does not stop deployment. Use `ansible.builtin.assert` or `ansible.builtin.fail` to ensure the pipeline fails on violation.

### 6.3. Do Not Confuse Loop Items with Host Count

`loop` iterates through a **list of items on each selected host**; Ansible also executes tasks across multiple hosts in parallel according to forks/strategy. For example, 3 hosts with 4 items each in `loop` conceptually have up to 12 item iterations, though actual iterations depend on `when`, connectivity, and whether tasks skip or fail.

`--limit` narrows the host set; it does not reduce the number of items in `loop`. `loop_control.label` only changes how each item is displayed; it does not create retries or iterate across other hosts.

## 7. When Waiting for a Condition: `until`, `retries`, `delay`

`when` decides **whether to run a task**. `until` decides **whether to re-run a task to wait until a condition is met**.

Example waiting for a web app's health endpoint to return HTTP 200 on that host:

```yaml
- name: Wait for application health endpoint
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health_check
  until: health_check.status == 200
  retries: 5
  delay: 3
  when: "'web' in group_names"
```

- `register` stores each attempt's result and the final result as exposed by the module/Ansible.
- `until` checks the success condition after each attempt; if not yet met, Ansible retries according to `retries` and `delay`.
- `when` decides whether this task applies to the current host.
- The `uri` module performs the HTTP connection from wherever the module runs; here the loopback URL targets the Linux managed node unless delegated elsewhere.

This example assumes the app is already running on port `8080`. If the service has not started, the endpoint does not exist, or the network is blocked, the task can fail after all attempts. Do not use excessive retries to mask deployment errors.

`until` and `when` are **independent conditions**: a task can be skipped completely if `when` is false; if eligible to run, `until` governs retries on that host.

## 8. Comprehensive Practice Scenario

Let us build a test playbook across three machines: one Ubuntu web server, one RHEL web server, and one worker. One web server is also placed in the `canary` group. The goal is to choose the proper installation module for each OS, validate Nginx configuration before managing the service, and display canary results.

### 8.1. Minimal Structure

```text
ansible-branch-demo/
├── inventories/
│   └── staging/
│       └── hosts.yml
└── playbooks/
    └── site.yml
```

File `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-ubuntu-01:
          ansible_host: 192.0.2.11
          ansible_user: deploy
        web-rhel-01:
          ansible_host: 192.0.2.12
          ansible_user: deploy
    workers:
      hosts:
        worker-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
    canary:
      hosts:
        web-ubuntu-01: {}
```

The IPs belong to documentation ranges; replace them with addresses of authorized test machines. The `canary` group contains `web-ubuntu-01` alongside the `web` group. Hostnames only hint at OS type; **actual gathered facts** decide branching.

Prerequisites: the control node has Ansible; managed nodes have SSH, compatible Python, and `sudo` privileges for the configured user; web hosts have repositories providing Nginx and an appropriate service manager. Do not run practice labs on live production servers without assessing package installation and service startup impact.

### 8.2. Comprehensive Playbook

Create `playbooks/site.yml`:

```yaml
---
- name: Conditional configuration across multiple machine types
  hosts: all
  gather_facts: true
  become: true

  tasks:
    - name: Announce host and its groups
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} belongs to {{ group_names | join(', ') }}
          and has OS family {{ ansible_facts['os_family'] }}

    - name: Confirm web hosts use supported OS families
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: "Web host uses an unsupported OS family"
      when: "'web' in group_names"

    - name: Install Nginx on Debian web hosts
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600
      when:
        - "'web' in group_names"
        - ansible_facts['os_family'] == 'Debian'
      register: nginx_apt_install

    - name: Install Nginx on Red Hat web hosts
      ansible.builtin.dnf:
        name: nginx
        state: present
      when:
        - "'web' in group_names"
        - ansible_facts['os_family'] == 'RedHat'
      register: nginx_dnf_install

    - name: Read Nginx configuration file status
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      when: "'web' in group_names"
      register: nginx_config_stat

    - name: Confirm Nginx configuration file exists
      ansible.builtin.assert:
        that:
          - nginx_config_stat.stat.exists | default(false)
        fail_msg: "Missing /etc/nginx/nginx.conf after installing Nginx"
      when: "'web' in group_names"

    - name: Validate Nginx configuration syntax
      ansible.builtin.command:
        argv:
          - /usr/sbin/nginx
          - -t
      register: nginx_validation
      changed_when: false
      failed_when: false
      when:
        - "'web' in group_names"
        - not ansible_check_mode

    - name: Block when Nginx fails syntax validation
      ansible.builtin.assert:
        that:
          - nginx_validation.rc == 0
        fail_msg: "nginx -t failed; not proceeding to start service"
      when:
        - "'web' in group_names"
        - not ansible_check_mode
        - nginx_validation is defined
        - not (nginx_validation is skipped)

    - name: Enable and start Nginx after valid configuration
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
      when:
        - "'web' in group_names"
        - not ansible_check_mode
        - nginx_validation is defined
        - not (nginx_validation is skipped)
        - nginx_validation.rc == 0

    - name: Notify for canary hosts
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} is in the canary group"
      when:
        - "'web' in group_names"
        - inventory_hostname in groups.get('canary', [])
```

Points to observe:

- Installation tasks run only on the **web group** and matching `os_family`. `worker-01` does not run Nginx tasks.
- The `assert` task validates OS type before package installation, reducing the risk of "passing the entire playbook without configuring anything."
- `register` on APT/DNF tasks saves package installation results; this example does not use them to gate the service because a more important check is **Nginx configuration validation**.
- `stat` and `assert` verify the configuration file exists. `nginx -t` further checks its contents; `failed_when: false` captures the exit code so `assert` can provide a clear failure message.
- Service management runs only when configuration syntax passes. In check mode, the real command validation and service management tasks are intentionally skipped; that **does not mean the application is verified to run**.
- The `canary` group is used only for notification here. To **restrict an actual rollout**, specify an appropriate inventory/pattern/`--limit` on the command line or design a separate play for the canary stage.

A natural extension after this lesson is turning the web tasks into a role, separating variables into `group_vars`/`host_vars`, using Jinja2 templates for app configuration, and handlers to reload when templates change. External collections can provide platform-specific modules. This boundary lets you reuse logic without creating separate playbooks for each host.

### 8.3. Pre-Run Checks

From the root directory `ansible-branch-demo/`:

```bash
# Inspect inventory sources and web/workers/canary groups.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Check syntax and list hosts/tasks determinable statically.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks

# Preview on the canary group, noting check-mode limitations.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit canary --check --diff
```

`--syntax-check` detects syntax/structural errors but does not evaluate `when` branches on hosts. `--list-tasks` still lists tasks that may be skipped at runtime. `--check` predicts changes on supported modules, but `command` does not run runtime checks like a real execution, which is why the playbook intentionally skips `nginx -t` in check mode.

A check-mode run on a fresh machine without Nginx installed will not actually install the Nginx package; the subsequent `stat` task may find the config file missing and `assert` will fail. This is a limitation of simulating interdependent tasks, **not proof that a real run will fail**.

### 8.4. Staged Real Runs and Verification

After confirming the right environment and deployment authorization:

```bash
# Wave 1: run on canary.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit canary

# Check results before expanding to all web hosts.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web

# To test only the RHEL web host:
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web-rhel-01
```

Running with `--limit canary` restricts `hosts: all` to `web-ubuntu-01`. The workers group is not configured in this wave. When running `--limit web`, both web hosts are selected and each follows its respective OS branch. Note that `--limit web` in this example will **run against canary again** alongside the remaining host; desired-state modules help reduce repeated changes, though package installs and service restarts still require monitoring.

After running, verify Nginx is properly installed, config files are valid, the service is running, and the application serves traffic as intended. The playbook's `assert` tasks check certain preconditions; they do not replace user-facing health checks, security checks, or rollback capability.

## 9. Extended Scenarios: Task Results Driving Another Branch

### 9.1. Checking a File Before Deploying New Configuration

On machines that may not yet have an application config file:

```yaml
- name: Check whether old configuration exists
  ansible.builtin.stat:
    path: /etc/myapp/config.yml
  register: old_config

- name: Create backup only if old configuration exists
  ansible.builtin.copy:
    src: /etc/myapp/config.yml
    dest: /etc/myapp/config.yml.backup
    remote_src: true
    mode: "0600"
  become: true
  when: old_config.stat.exists | default(false)
```

`remote_src: true` tells `copy` that the source resides **on the managed node**, not the control node. This snippet assumes suitable read/write permissions and merely illustrates conditionals; a static backup with a fixed filename does not replace versioned backup/rollback workflows when sensitive configurations change over time.

### 9.2. A Non-Zero Check Result Does Not Mean a Connection Error

```yaml
- name: Check if systemd is running
  ansible.builtin.command:
    argv:
      - /usr/bin/systemctl
      - is-system-running
  register: systemd_state
  changed_when: false
  failed_when: false

- name: Display status returned by systemctl
  ansible.builtin.debug:
    msg: "systemd rc={{ systemd_state.rc }}, state={{ systemd_state.stdout | default('') }}"
```

The example command may return a non-zero exit code when systemd is in `degraded` state, when systemd is not used, or when `/usr/bin/systemctl` does not exist. It is not a standardized "is Linux healthy" check; it merely illustrates preserving `rc` and `stdout`, then **interpreting them according to the command's contract** before making decisions.

Do not indiscriminately set `ignore_errors: true` on failing tasks, as it masks real configuration errors. If you need to test and follow an error branch, consider purposeful `failed_when` or `block`/`rescue` to log and handle failures transparently.

### 9.3. `block`, `rescue`, and Conditionals for a Group of Tasks

When several tasks share a condition, attach `when` to a `block`:

```yaml
- name: Steps only for web
  when: "'web' in group_names"
  block:
    - name: Verify configuration path
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: config_info

    - name: Require configuration file to be present
      ansible.builtin.assert:
        that:
          - config_info.stat.exists | default(false)
  rescue:
    - name: Log web preparation error
      ansible.builtin.debug:
        msg: "Web processing block failed on {{ inventory_hostname }}"

    - name: Stop host with clear message
      ansible.builtin.fail:
        msg: "Insufficient conditions to configure web host"
```

A condition attached to a block applies to tasks within the block's scope; `rescue` is the handling flow when a task inside the block fails according to Ansible's error mechanism. `rescue` is not a catch-all for every error type—in particular `UNREACHABLE` connection errors or syntax errors are not handled like normal task failures. This is far better than "ignoring all errors" and continuing to configure a host in an unknown state.

## 10. Common Errors and Resolutions

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| Task using `ansible_facts['os_family']` reports undefined | Play has `gather_facts: false`, facts not gathered, or missing from cache | Enable fact gathering or call `setup` before reading |
| Task runs mistakenly on worker | `hosts: all` missing `web` condition or wrong group | Inspect `ansible-inventory --graph`, `--list-hosts`, and `group_names` |
| Both Debian/RedHat branches skipped | Facts differ from expected or OS unsupported | Safely debug OS facts, add `assert` to fail clearly |
| Condition with `{{ }}` emits warning | Using string interpolation syntax in `when` | Write the expression directly in `when` |
| Multiple conditions intended as OR never run | Lines in `when: [ ... ]` are joined with AND | Use `or`/`in` or parentheses to express intent |
| Accessing `groups['canary']` reports undefined | Inventory lacks `canary` group | Use `groups.get('canary', [])` if optional; `assert` if required |
| Reading `result.rc` fails | Task never ran, was skipped, or module lacks `rc` | Check `is skipped`, `is defined`, and module output contract |
| Check command `rc != 0` yet pipeline continues | Set `failed_when: false` and forgot assert/fail step | Add `assert` or `fail` to halt on invalid state |
| Loop task filters items incorrectly | Mistakenly assuming `when` evaluates once for the whole loop | Check `item` and per-item condition |
| Loop result lacks `results` as expected | Task did not run as a loop or skipped unexpectedly | Inspect actual structure, use `default([])` in context |
| `--syntax-check` passes yet task fails | Static checks do not evaluate host state, repos, or runtime output | Run on staging and verify postconditions |
| Check mode reports missing file after package task | Check mode did not install package so dependent file is absent | Account for simulation limits and test on recoverable host |
| Variable in `when` written as string `"false"` | String is not equivalent to strongly typed boolean | Declare YAML `true`/`false` and validate external inputs |

## 11. Safe Operational Principles

- **Narrow from outside in:** Choose the right inventory and `hosts:`/`--limit` before using `when`. Group-based conditions do not replace access controls or production approval gates.
- **Use appropriate facts:** Base decisions only on gathered data or explicit variable sources; never guess OS from hostnames. Record `ansible-core` and collection versions when results differ across runners.
- **Test logic on each representative:** If managing Debian and RedHat, test on representatives of both. One successful run on Ubuntu does not test the DNF branch.
- **Do not mask meaningful errors:** Use `failed_when: false` or `ignore_errors` only with an explicit handling branch; unmet conditions should fail or skip per policy.
- **Separate intent from reality:** `register` reflects module results, not client-side service verification or application health checks.
- **Protect data:** `stdout`, `stderr`, or `debug` output can expose tokens, keys, or sensitive configs. Use Ansible Vault/secrets manager for secret sources, limit logging, and consider `no_log: true` for appropriate tasks.
- **Refactor stable logic into roles:** As conditions grow, separate tasks by OS, group, and function using roles or structured includes/imports; use Jinja2 for config values rather than cramming deployment branches into one template.
- **Verify before, validate after:** Use `--syntax-check`, `--list-hosts`, `--list-tasks`, and `--check --diff` where helpful, deploy canary, and re-run to check idempotence. Do not treat these commands as full proof for all runtime conditional branches.

## 12. Self-Check Exercises

**Exercise 1 — Two OS Families.** A play targets `hosts: web`, with one Ubuntu host and one Rocky Linux host in inventory. Write two tasks installing Nginx via `apt`/`dnf` with `when` on `os_family`, and state what precondition must be met before tasks use facts.

**Exercise 2 — AND and OR.** You want a task to run if the host belongs to `web` **and** the environment is `dev` or `staging`. Write the correct `when`, and explain why three separate list lines do not automatically mean OR.

**Exercise 3 — Optional Canary Group.** Why might `inventory_hostname in groups['canary']` fail? Write a safe condition when the group is optional and propose how to block deployment if the canary group is required.

**Exercise 4 — Result Object.** A `command` task has `register: probe`, `changed_when: false`, `failed_when: false`, and returns `rc=2`. Does Ansible immediately mark the task failed? What must be checked in the next task to stop the rollout?

**Exercise 5 — Skip and Undefined.** Why can a task skipped due to `when` make `probe.rc` unreadable? Write conditions ensuring the result exists, was not skipped, and has `rc=0`.

**Exercise 6 — Loop.** A list contains three dictionaries with `enabled` set to true, false, and true respectively. Write a `file` task creating directories at `item.path` when `enabled=true`. How many items are actually processed?

**Exercise 7 — Canary and Expansion.** Inventory has group `web` (10 hosts) and group `canary` (1 host also in `web`). Write commands to check the host set, test-run canary, and expand to web; explain why the `canary` group is not an authorization mechanism.

**Exercise 8 — Check Mode Error.** A `--check` run on a fresh machine does not install Nginx, causing a subsequent `stat` task to report the config missing. Does this prove the playbook will fail during a real run? How should you properly test it?

**Answer Key:** (1) `when: ansible_facts['os_family'] == 'Debian'` or `RedHat`, requiring fact gathering/setup beforehand. (2) `'web' in group_names and deployment_environment in ['dev','staging']`. (3) Use `groups.get('canary', [])`, and `assert` when a group is required. (4) The task may still be marked succeeded because of `failed_when: false`; check `probe.rc == 0` in `assert` or `fail`. (5) Check `probe is defined`, `not (probe is skipped)`, then `probe.rc == 0`. (6) Two items with `enabled=true` run. (7) `--list-hosts`, `--limit canary`, then `--limit web`; authorization is a separate layer. (8) This is a check-mode limitation with interdependent tasks; run for real on a recoverable staging host and verify state.

## Summary

Branching by **facts**, **host groups**, and **task results** enables a single Ansible playbook to accurately handle diverse machine types and operational states without duplicating workflows per case. `when` selects tasks conditionally; `ansible_facts` provides collected system data; `group_names`/`groups` represent inventory structure; `register` lets later tasks depend on the status and output of earlier tasks. Combined with `loop`, conditions are evaluated per item, while `until` repeats an action while waiting for a condition to be satisfied. Always validate variables, distinguish skipped results from real failures, target the right hosts, test branches on representative environments, and verify post-deployment to maintain consistent, verifiable, and safer infrastructure configuration.
