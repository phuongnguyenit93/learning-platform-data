# Desired State, Convergence, and Idempotence in Ansible

When managing infrastructure manually, operators typically record **actions to take**: install a package, edit a configuration line, start a service. With Ansible, a more effective approach is to describe the **outcome to maintain**: the package is installed, the file content matches the standard template, and the service is running and enabled at boot. Ansible connects to machines in the inventory, executes modules via a playbook, and brings actual state in line with the described state.

Three foundational concepts behind this way of operating are **desired state**, **convergence**, and **idempotence**. Understanding how they differ helps you write playbooks that are safe to run repeatedly, handle unexpected **configuration drift**, and predict impact before deploying across many machines.

## 1. Desired State: Describing the Target

**Actual state** is what currently exists on a machine: software versions, file permissions, configuration contents, running processes, user accounts, and other settings. **Desired state** is the set of conditions an administrator wants the system to satisfy after Ansible finishes running.

For example, for a web server:

| Target | Initial actual state | Desired state |
| --- | --- | --- |
| Package `nginx` | Not installed | Package `nginx` is present |
| File `/etc/nginx/nginx.conf` | Wrong content or wrong permissions | Matches template, owned by `root`, mode `0644` |
| Service `nginx` | Stopped | Running |
| Start at boot | Disabled | Enabled |

In a playbook, these states are typically expressed through module parameters:

```yaml
- name: Ensure nginx package is installed
  ansible.builtin.apt:
    name: nginx
    state: present

- name: Ensure nginx service is running and enabled at boot
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
```

Here, `present` expresses the presence of the package; `started` expresses the running state; `enabled: true` expresses the auto-start configuration. If the condition is already met, the module can complete without making any changes.

Some state values have different meanings depending on the module. For example, `state: latest` on a package management module requests the latest version available in the configured package sources, so the result can change when a repository publishes a new version. `state: restarted` on a service module actively requests a restart, unlike `state: started`, which only ensures the service is running. Therefore, you cannot interpret every `state` value identically.

### Where Does the Target Configuration Come From?

In Ansible, desired state is determined by combining:

- **Inventory**: selects the machines in scope, such as the `webservers` group.
- **Playbooks and tasks**: invoke modules to ensure each specific condition.
- **Variables and Jinja2 expressions**: determine configuration values for an environment or host group.
- **Templates, roles, and collections**: reuse how configurations are generated, organize steps, and provide required modules.

For instance, the same template can set Nginx's `worker_connections` to `512` in a test environment and `2048` in production via variables. Each machine can have **different target values** while still using the same management approach. Variables and data sources must be managed consistently so the target does not shift unexpectedly between runs.

Ansible executes tasks in the order defined in the playbook. A playbook itself still contains control logic such as `when`, `loop`, handlers, and commands with side effects; not every task is automatically declarative or idempotent just because it appears in YAML.

## 2. Idempotence: Re-Running Without Causing Additional Changes

A state transformation `T` is called **idempotent** when applying it twice has the same state effect as applying it once:

\[
T(T(S)) = T(S)
\]

In configuration management: if the environment and input parameters remain unchanged, once a task has brought a target to the desired state, running that task again **does not need to modify the target again**.

For example, `ansible.builtin.file` ensures a directory exists with the specified permissions:

```yaml
- name: Ensure application directory has appropriate permissions
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: '0755'
```

- **First run**: if the directory does not exist or its metadata is wrong, Ansible creates/fixes the directory and usually reports `changed`.
- **Subsequent run**: if the state is still correct, the task usually reports `ok`; no new edits occur.
- **After drift**: if someone changes the directory permissions to `0777`, the next run can report `changed` because Ansible restores the permissions to `0755`. This is the expected behavior of an idempotent task.

Idempotence **does not mean** every run must always report `changed=0`. It only means that re-running with the **same inputs and the same already-achieved state** does not continue producing changes. External factors such as a user editing a file, package repository updates, or changed configuration variables can cause a later run to repair the state.

In execution results, `ok` and `changed` are statuses reported by modules, not absolute proof of correctness. A command might report `ok` even if business data is wrong when the check condition is too weak; conversely, a task might always report `changed` even though the underlying operation makes no useful difference if the module or `changed_when` is misconfigured.

## 3. Convergence: Repeated Applications Bring the System to the Target

**Convergence** is the property of the configuration application process: starting from an actual state different from the target, executing management steps brings the system to a state that satisfies the desired conditions.

Given an initial state `S₀`, successive runs form a sequence:

```text
S₀: Nginx not installed, service not running
      │ Run playbook
      ▼
S₁: Nginx installed, config written; service not running due to transient error
      │ Fix root cause, re-run playbook
      ▼
S*: Nginx installed, config valid, service running and enabled
      │ Re-run under the same conditions
      ▼
S*: No further changes needed
```

In this example, idempotent tasks make it **safe to re-run** steps that already succeeded, while steps that did not yet reach the target still get a chance to complete. Practical convergence depends on conditions such as a feasible target configuration, reachable hosts, sufficient privileges to modify state, available package sources, a service capable of starting, and no agent continuously modifying state in the opposite direction.

By default, Ansible **does not run continuously as a background controller**. The system is only checked and remediated at the moment you trigger the playbook, via a pipeline or a schedule. Convergence is also not guaranteed if a task consistently fails, two tasks enforce conflicting values, or external changes occur nonstop.

### Distinguishing the Three Concepts

| Concept | Question to answer | Illustration |
| --- | --- | --- |
| Desired state | **How should** the system look? | Nginx is installed and running. |
| Convergence | Does applying configuration **bring the system to the target**? | From a machine without Nginx to a machine serving requests. |
| Idempotence | Does **re-running** cause unnecessary changes once the target is reached? | A `state: started` task does not restart an already running service. |

A `systemctl restart nginx` command run on every pass may leave the service running afterward, yet every run interrupts the process. It may contribute to reaching the final condition, but it is **not idempotent in operational impact**. Conversely, a task with an overly weak check might do nothing on every run (looking idempotent), yet fail to bring the system to the right state (not convergent).

## 4. Complete Example: Managing Nginx Configuration with a Playbook

The example below assumes machines in the `webservers` group run Debian/Ubuntu, are reachable via SSH, the deploy account has `become` privileges, and the necessary components for Ansible to manage the targets are installed.

**Inventory** (`inventory.ini`):

```ini
[webservers]
web01.example.com ansible_user=deploy
web02.example.com ansible_user=deploy
```

**Playbook** (`site.yml`):

```yaml
---
- name: Maintain web server state
  hosts: webservers
  become: true

  vars:
    nginx_worker_connections: 1024

  tasks:
    - name: Ensure nginx package is present
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Ensure nginx configuration file matches standard
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: 'nginx -t -c %s'
      notify: Reload nginx configuration

    - name: Ensure nginx is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Reload nginx configuration
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Template** (`templates/nginx.conf.j2`):

```nginx
user www-data;
worker_processes auto;
pid /run/nginx.pid;

events {
    worker_connections {{ nginx_worker_connections }};
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    access_log /var/log/nginx/access.log;
    error_log /var/log/nginx/error.log;
    sendfile on;
    include /etc/nginx/conf.d/*.conf;
}
```

In this example, `ansible.builtin.apt` checks whether the package is present before installing; `ansible.builtin.template` only replaces the file when content or metadata needs updating; `ansible.builtin.service` ensures both `started` and `enabled` conditions. The `validate` parameter requests syntax validation of the candidate configuration using `nginx -t` before replacing the target file. The validation command may depend on the environment and included files, so test it against your system's actual Nginx structure.

The `Reload nginx configuration` handler is notified via `notify` when the template task reports a change. If multiple tasks notify the same handler, Ansible typically runs that handler only once at the corresponding handler flush point. When the file does not change, the handler is not notified and no reload occurs. This avoids unnecessary reloads or restarts on every run.

Typical progression:

| Run | Prior state | Expectation |
| --- | --- | --- |
| Run 1 | Package not installed, file differs from standard, service not running | Tasks needing changes report `changed`; handler runs if template changed. |
| Run 2 | Nobody modified the system or configuration variables | Tasks report `ok`, handler is not called; recap may show `changed=0`. |
| Run 3 | Someone edited `nginx.conf` | Template restores content and reports `changed`; handler reloads configuration. |

These outcomes are **illustrative expectations**, not an execution transcript. They only hold if modules behave normally, the configuration is valid, environment conditions are stable, and no changes occur outside the playbook.

## 5. Tasks That Easily Break Idempotence

### 5.1. Running Commands with Side Effects Every Time

```yaml
- name: Non-idempotent example - append a line on every run
  ansible.builtin.shell: 'date >> /var/log/myapp-deploy.log'
```

On each run, a new line is appended to the log, regardless of whether the machine has already reached the desired state. `shell`, `command`, custom scripts, and custom API calls are **not idempotent by default**. If the goal is to ensure a configuration line appears exactly once, use a dedicated module such as `ansible.builtin.lineinfile`, `template`, or `copy` instead of appending with `echo >>`.

If you genuinely must run a one-time initialization command, use an appropriate guard condition:

```yaml
- name: Initialize application when completion marker is absent
  ansible.builtin.command:
    cmd: /usr/local/bin/myapp-init
    creates: /var/lib/myapp/.initialized
```

`creates` causes the module to skip the command if the path already exists. A **mandatory requirement** is that `/usr/local/bin/myapp-init` must create `/var/lib/myapp/.initialized` itself **after** successful initialization; otherwise, the guard does not accurately reflect state. A completion marker is also insufficient if the program can fail partway while still leaving the marker behind. For critical configuration, check actual business/system conditions rather than relying solely on a marker file.

### 5.2. Forcing an Action on Every Run

```yaml
- name: Always restart service
  ansible.builtin.service:
    name: nginx
    state: restarted
```

`restarted` requests a restart whenever the task runs. To maintain service availability, use `state: started`; when configuration changes, use a handler to reload or restart **only when there is a reason**. Similarly, `state: reloaded` requests a service reload when the task is invoked, so it generally belongs in a handler tied to configuration changes.

### 5.3. Target Values Changing Between Runs

Templates containing the current timestamp, unfixed random tokens, or constantly changing query results can generate different content on every pass, causing the `template` task to repeatedly report `changed`. Variables in inventory, group vars, host vars, and Jinja2 should yield **stable results when inputs are unchanged**. When versions or secrets must change, update the value source in a controlled way; for sensitive data, Ansible Vault can be used to encrypt data at rest.

### 5.4. Hiding `changed` Instead of Controlling Changes

```yaml
- name: Example that only masks changed output, does not make command idempotent
  ansible.builtin.shell: 'echo x >> /tmp/example.txt'
  changed_when: false
```

`changed_when: false` only alters **how Ansible reports**; it does not stop the command from appending another line. Misreporting `changed` can also suppress signals needed to `notify` handlers or help operators detect drift. Prefer state-declaring modules and accurate guards; only use `changed_when` when you can clearly explain the actual condition representing a change.

## 6. Verifying Whether a Playbook Achieves and Maintains State

An appropriate testing workflow in a development or staging environment:

1. **Syntax check** to catch YAML errors and playbook structure issues.
2. **Preview changes** using check mode and diff mode, if the relevant modules support them.
3. **First real run**; verify that tasks modified the intended objects and the service works as required.
4. **Second real run with the same inputs**, with no external changes; review any tasks still reporting `changed`.
5. **Introduce controlled drift in a test environment**, such as changing file permissions, then re-run and verify Ansible detects and restores the target state.

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
ansible-playbook -i inventory.ini site.yml
ansible-playbook -i inventory.ini site.yml
```

`--check` attempts to predict changes without applying them; results can be incomplete or inaccurate for modules without full check-mode support, tasks depending on newly created state, and certain external operations. `--diff` shows differences on tasks that support diff, so avoid exposing secrets in output or CI logs. Never treat `--check` as proof that a real run will succeed.

In the recap, distinguish:

```text
ok=...  changed=...  unreachable=...  failed=...
```

`changed=0` on a re-run is a **good sign**, but not sufficient to conclude a playbook is high quality. You must verify actual outcomes: the service responds properly, the configuration is valid, permissions are appropriate, no data was lost, and all target conditions are met. If a task keeps reporting `changed`, identify the specific cause: changing input values, a module not recognizing current state, a handler triggered unnecessarily, or genuine drift on the system.

## 7. Operating Across Many Machines: Conditions for Reliable Convergence

For a group of machines in the inventory, Ansible applies tasks to each host. Each host may start in a different initial state: machine A already has Nginx installed, machine B does not, and machine C has a manually edited configuration. The same playbook may cause A to report `ok` while B and C report `changed`, provided the target conditions for all three are the same or intentionally customized via variables.

For stable management at scale:

- **Establish a canonical configuration source**: place variables, templates, and roles under version control; restrict out-of-band manual edits.
- **Keep dependency ordering clear**: for example, install packages before placing configuration files, and place configuration files before reloading services.
- **Prefer dedicated modules**: use `apt`, `package`, `file`, `template`, `service`, `user`, etc. instead of shell commands when a module accurately models the state to maintain.
- **Limit deployment scope**: roll out gradually by host group and verify results before expanding; separate variables per environment.
- **Handle realistic failures**: ensure playbooks can be re-run after transient errors; inspect steps that cannot be trivially rolled back, such as data migrations or external resource changes.
- **Distinguish drift detection from remediation**: running in check mode to observe is a different activity from running a playbook for real to restore state; schedule or trigger each deliberately.

For destructive changes, such as deleting data or altering schemas, a task can be technically idempotent yet still operationally unsafe. You must evaluate impact, preconditions, and recoverability rather than judging solely by `changed=0` on the second pass.

## 8. Knowledge Self-Check

1. A `service: state: started` task runs twice, and the second run reports no change. Which property does this illustrate? **Idempotence**, provided inputs and relevant state did not change.
2. A machine is missing an application package. A playbook successfully installs the package, writes the configuration, and starts the service. What happened? **Convergence** from the actual state to the desired state.
3. A template inserts a fresh timestamp on every run and always reports `changed`. How can this be fixed? Generate a timestamp only when genuinely needed or put a stable value in a managed variable; do not use `changed_when: false` to hide the discrepancy.
4. You re-run a playbook and see `changed=0`—is that enough to conclude the system is right? **No**. You must check actual conditions, especially operational outcomes and whether modules accurately report state.
5. After someone manually alters file permissions, the `file` task reports `changed` again to fix them. Did the task lose idempotence? **No**. The actual state input changed, so work was needed to return to the target.

The key takeaway when writing Ansible is: **desired state defines the target, convergence is about reaching the target, and idempotence enables repeated application without redundant operations once the target is maintained**. Combining these three principles with inventory, variables, templates, handlers, and pre/post-run checks makes multi-machine infrastructure management consistent and predictable.
