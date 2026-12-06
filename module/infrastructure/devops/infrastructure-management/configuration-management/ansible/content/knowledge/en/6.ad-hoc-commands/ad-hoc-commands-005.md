# Managing Packages, Files, and Services via Ansible Ad Hoc Commands

## Learning Objectives

After this lesson, you will be able to:

- Use the syntax `ansible <host-pattern> -m <module> -a '<arguments>'` to execute a task across one or more machines from an inventory.
- Distinguish managing **software packages**, **files/directories**, and **services** using desired-state modules.
- Choose the right module among `ansible.builtin.package`, `apt`, `dnf`, `file`, `copy`, `stat`, `service`, and `systemd_service` for the appropriate situation.
- Verify target machine scope, preview changes with `--check`/`--diff`, and understand `ok`, `changed`, `failed`, and `unreachable` results.
- Apply ad hoc commands in a controlled manner and recognize when to transition a sequence of operations into a playbook, role, and CI/CD workflow.

## 1. What Problem Do Ad Hoc Commands Solve?

In DevOps operations, engineers sometimes need to handle a short task across multiple machines: ensuring Nginx is installed, creating a standard directory, distributing a configuration file, or starting a service. SSHing into each machine to run manual commands makes operations repetitive, error-prone, and hard to compare across hosts.

**Ad hoc commands** let you invoke an Ansible module directly against hosts selected from an inventory **without writing a separate playbook** for every small task. This is part of infrastructure configuration automation with Ansible: the same inventory, connections, modules, and privilege escalation mechanisms are still used for quick operations.

For example, given two Ubuntu machines in the `web` group, a single command can ask both to reach the state "Nginx package is installed":

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present'
```

Unlike running `apt install nginx` over SSH on each machine, the `apt` module operates by **desired state**: if the package is already present, it normally does not need to reinstall it. Even so, an ad hoc command remains an **actively triggered one-off execution**, not continuous drift monitoring and remediation.

Suitable scenarios include quick connectivity health checks, verifying state, applying simple scoped fixes, and testing a module before putting it into a playbook. For workflows with multiple dependent steps, error handling, handler notifications, complex templates, and long-term governance, playbooks/roles are more appropriate.

## 2. Syntax and How Ansible Selects Target Machines

General structure:

```text
ansible [options] <host-pattern> -m <module-FQCN> -a '<arguments>'
```

| Component | Meaning | Example |
| --- | --- | --- |
| `-i` / `--inventory` | Select inventory source (static file, plugin, or dynamic script) | `-i inventory.ini` |
| `<host-pattern>` | Select hosts/groups from the inventory | `web`, `all` |
| `-m` / `--module-name` | Module to execute; prefer FQCN | `-m ansible.builtin.file` |
| `-a` / `--args` | Arguments passed to the module | `-a 'path=/srv/demo state=directory'` |
| `-u` / `--user` | User for connecting from the control node | `-u deploy` |
| `-b` / `--become` | Request privilege escalation on target if configured | `-b` |
| `-K` / `--ask-become-pass` | Prompt for the privilege escalation password when needed | `-K` |
| `--limit` | Narrow the already selected host set | `--limit web01` |
| `--check` | Ask the module to simulate changes if supported | `--check` |
| `--diff` | Display before/after differences where supported by the module | `--diff` |
| `-f` / `--forks` | Limit the number of parallel worker processes | `-f 2` |

**FQCN** (Fully Qualified Collection Name) such as `ansible.builtin.apt` pinpoints which collection a module comes from; this is especially helpful when projects use multiple collections.

### 2.1. Sample Inventory for Practice

Create `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[workers]
worker01 ansible_host=192.0.2.21 ansible_user=deploy
```

The `192.0.2.0/24` addresses here are **documentation-only addresses**; replace them with the IP/DNS of test machines you are authorized to manage. Linux machines require working SSH connectivity and a Python version compatible with standard modules; tasks that install packages, write to system directories, or manage services generally require `sudo` or an equivalent privilege escalation mechanism.

Verify the inventory and connectivity:

```bash
# View groups and hosts present in the inventory.
ansible-inventory -i inventory.ini --graph

# Ansible-style ping: verify connectivity and module execution capability.
ansible -i inventory.ini web -m ansible.builtin.ping

# Test only a single host still belonging to the web group.
ansible -i inventory.ini web --limit web01 \
  -m ansible.builtin.ping
```

`ansible.builtin.ping` does not send ICMP packets like the OS `ping` command. For Linux managed nodes over SSH, it verifies that Ansible can connect and run Python-based modules. If this step fails, troubleshoot SSH, host keys, accounts, Python on the target, and permissions before running state-changing commands.

### 2.2. Distinguishing Group Selection, Limits, and Privileges

`web` selects both `web01` and `web02`; `all` selects every host in the active inventory source, which may also include the `workers` group. `--limit web01` only **narrows** the selected set: it cannot add a host outside the initial `host-pattern`.

Use `-b` when a module needs to modify system packages, root-owned files, or services. `-b` does not grant administrative rights by itself: the connection account must still be authorized for privilege escalation. If a sudo password prompt is required, add `-K`; in CI/CD, use managed secrets and least-privilege identities.

## 3. Managing Software Packages with Ad Hoc Commands

A web tier may require Nginx, curl, or network diagnostic tools installed consistently. Package management modules declare states such as `present` or `absent` and are generally idempotent under stable system conditions.

### 3.1. Ubuntu/Debian: `ansible.builtin.apt`

On two Ubuntu test machines:

```bash
# Ensure Nginx is installed and refresh APT cache when needed.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present update_cache=true cache_valid_time=3600'

# Re-run the same command to observe idempotence.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present update_cache=true cache_valid_time=3600'
```

Explanation:

- `name=nginx` specifies the package name in the OS APT repositories.
- `state=present` ensures the package exists without actively upgrading to the latest version on every run.
- `update_cache=true` requests refreshing APT metadata when appropriate; `cache_valid_time=3600` avoids repeated updates if the cache is fresh within one hour.
- `-b` uses configured privilege escalation to execute package operations.

A host without Nginx typically returns `changed` when the package is installed; a host that already has an appropriate package can return `ok`. Cache refreshes or package manager actions can also affect the outcome; do not assume every subsequent run is guaranteed to return `ok` under all conditions.

**Do not use `state=latest` carelessly in production.** That setting can upgrade packages to newer releases whenever repositories change, introducing drift between runs. When version pinning is needed, manage package versions in controlled repositories and test target environment compatibility.

### 3.2. RHEL/Fedora: `ansible.builtin.dnf`

For hosts in a `rhel_web` group running an OS with DNF:

```bash
ansible -i inventory.ini rhel_web -b \
  -m ansible.builtin.dnf \
  -a 'name=nginx state=present'
```

This example assumes your real inventory defines a `rhel_web` group and hosts with a working DNF setup. Do not run it verbatim against the sample inventory (which only has `web` and `workers`) and mistake an empty-host match for success.

### 3.3. Multi-Distribution: `ansible.builtin.package`

When you want Ansible to select the appropriate package manager:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.package \
  -a 'name=nginx state=present'
```

The `package` module acts as a generic abstraction over multiple package managers; behavior and extra parameters depend on the backend. Selecting the backend may require gathering facts about the host's package manager. Package names are not always identical across distributions; in cross-platform projects, branch explicitly using facts or roles and test on each OS.

### 3.4. Removing Packages Is a High-Impact Change

Syntactically, package modules support `state=absent`:

```bash
# SYNTAX example: remove a package; only run intentionally on a test host.
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=absent' --check
```

Here `--check` only requests a simulation on a supporting module. Before actually removing a package, check which services and dependent packages will be impacted; never treat package removal as trivially reversible just by reinstalling.

## 4. Managing Files and Directories

Ansible separates **path attributes** from **file contents**. The `file` module ensures directories, symlinks, or permissions match desired state; `copy` transfers content from the control node to target hosts; `stat` reads existing metadata; `template` renders files using Jinja2 variables.

### 4.1. Creating a Directory with Explicit Permissions Using `file`

Suppose web servers need `/srv/ansible-demo`:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'
```

- `path` is the path on the **managed node**.
- `state=directory` ensures the directory exists, creating missing parent directories depending on path and permissions.
- `owner`/`group` specify ownership.
- `mode=0755` grants read/execute to group and others while restricting write access to the owner.

In YAML playbooks, quote modes like `mode: '0755'` to avoid octal/numeric parsing pitfalls; in ad hoc `key=value` syntax, arguments are passed as text. Changing permissions on an existing path can affect applications relying on it, so inspect the current mode and impact scope first.

You can inspect metadata without modifying files:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/srv/ansible-demo'
```

`stat` output includes fields for path existence, file type, and permissions when accessible. This module is suited for diagnostics and does not create or alter directories.

### 4.2. Copying Files from the Control Node with `copy`

Suppose the control node has `files/index.html` containing:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Ansible Test Page</title>
</head>
<body>
  <h1>Test page managed by Ansible</h1>
</body>
</html>
```

Copy it to the web servers:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true'
```

`src` in this example is a **file on the control node**; `dest` is a **path on the managed node**. When running from your project directory, ensure `files/index.html` actually exists where Ansible resolves relative paths. `backup=true` tells Ansible to save a backup copy of an existing destination file when the module makes a change; it does not replace version control or a rollback plan.

The `copy` module compares target contents and attributes to avoid redundant transfers. If a machine serves a live website, overwriting `/var/www/html/index.html` alters the live page. Therefore, use this example only on test hosts or machines dedicated to this content.

Preview before writing:

```bash
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true' \
  --check --diff
```

`--check` simulates changes as supported by the module; `--diff` can display content or attribute differences. When a file holds secrets, diff output can expose sensitive data in the terminal or CI logs; avoid enabling diff on such files.

### 4.3. When to Use `file`, `copy`, `template`, or `lineinfile`?

| Module | Typically Used For | Notes |
| --- | --- | --- |
| `ansible.builtin.file` | Creating directories, setting owner/group/mode, symlinks, intentional removal | Does not write regular file contents |
| `ansible.builtin.copy` | Distributing static files or fixed content | `src` defaults to control node; destination must be writable |
| `ansible.builtin.template` | Rendering configs from `group_vars`/`host_vars` via Jinja2 | Needs a template file and variable source; fits playbooks/roles when complex |
| `ansible.builtin.lineinfile` | Ensuring a specific line exists or matches a regex | Needs a stable `regexp`; not ideal for managing large config files |
| `ansible.builtin.stat` | Reading path status and metadata | Does not change state |

Example using `lineinfile` on a **dedicated demo file** to practice without touching critical system configs:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.lineinfile \
  -a 'path=/srv/ansible-demo/settings.conf regexp=^APP_MODE= line=APP_MODE=demo create=true backup=true'
```

This task ensures the line `APP_MODE=demo` exists in the specified file. `regexp` identifies the line to replace; if the file does not exist yet, `create=true` allows creating it. Regex escaping can be affected by the active shell, so when tasks grow complex or involve special characters, YAML playbooks are much cleaner and safer syntactically.

Example using `template` when a Jinja2 template and inventory variables are already set up:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.template \
  -a 'src=templates/site.conf.j2 dest=/etc/nginx/conf.d/ansible-demo.conf owner=root group=root mode=0644'
```

The rendered template must be valid for the test host's Nginx setup. If the file changes, an ad hoc command **does not automatically trigger handlers** like a playbook with `notify`; you must validate the configuration and reload according to your defined procedure.

## 5. Managing Services with Ad Hoc Commands

After installing Nginx and deploying files, teams generally want the service enabled at boot and running across all web servers.

### 5.1. Enabling and Starting a Service

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

- `name=nginx` specifies the service name.
- `state=started` ensures the service is running; if it is already running, the module normally does not restart it.
- `enabled=true` ensures the service starts at boot when supported by the service manager.
- `service` is a generic interface that selects the managed node's appropriate service manager (such as systemd).

If you need to stop a service for planned maintenance, set `state=stopped`; to disable start-on-boot, set `enabled=false`. These changes directly impact application availability, so verify target hosts and timing carefully.

### 5.2. How Does Restart Differ from Reload?

| State / Request | Purpose | Impact to Consider |
| --- | --- | --- |
| `state=started` | Ensure service is running | Does not restart if already running |
| `state=stopped` | Ensure service is stopped | Can take the application offline |
| `state=restarted` | Request service restart | Can cause downtime; usually reports `changed` every run |
| `state=reloaded` | Request configuration reload | Requires service reload support; not guaranteed zero-downtime |
| `enabled=true` | Enable autostart at boot | Does not imply the service is currently running |

Example **once Nginx configuration syntax has been verified**:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=reloaded'
```

Reloading via `service` still requires deliberate use. Running two separate ad hoc commands (`copy`, then `service`) does not automatically carry the "reload **only when** config changes" semantics of `notify`/handlers in a playbook.

### 5.3. On systemd Systems

When systemd-specific features are needed, use `ansible.builtin.systemd_service`:

```bash
# Equivalent way to ensure service is running and enabled on systemd hosts.
ansible -i inventory.ini web -b \
  -m ansible.builtin.systemd_service \
  -a 'name=nginx state=started enabled=true'
```

If managing custom systemd unit files and you **modified a unit**, `daemon_reload=true` may be needed for systemd to reload unit definitions. This is not a substitute for reloading Nginx's own application config. When systemd-specific options are unnecessary, `ansible.builtin.service` is usually the more portable choice.

### 5.4. Inspecting Services Before Acting

You can gather service facts:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service_facts
```

`service_facts` returns data on services recognized by the system. Key names and values vary across service managers, so do not treat one OS's output as a universal template. For a quick `command` check like `systemctl is-active nginx`, the binary can return a non-zero exit code when the service is stopped; treat that as a status to interpret, not automatically a connection failure.

## 6. Hands-On Scenario: Preparing Two Ubuntu Web Servers

Assume `web01` and `web02` are test Ubuntu machines with Python, SSH, and `sudo` access, and the control node has `files/index.html`. Goal: both machines have Nginx installed, a demo directory, HTML content, and the service running.

### 6.1. Verify and Preview Scope

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini web -m ansible.builtin.ping

# Preview changes on web01 only.
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' --check
```

Verify groups and target host counts before applying changes; avoid running against `all` unthinkingly if the inventory also contains databases or other tiers.

### 6.2. Apply Step by Step

```bash
# 1. Ensure Nginx package is installed.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present'

# 2. Create demo directory.
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'

# 3. Deploy sample HTML page to target hosts.
ansible -i inventory.ini web -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true'

# 4. Enable and start Nginx service.
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

In this scenario, updating static HTML content does not require reloading Nginx in a standard static-file setup. If you modify Nginx configuration files, always validate syntax and determine whether a reload or restart is required.

### 6.3. Verify and Re-Run

```bash
# Read metadata of the HTML page after deployment.
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/var/www/html/index.html'

# Verify OS-managed services.
ansible -i inventory.ini web -b \
  -m ansible.builtin.service_facts

# Re-run the directory management task to observe status.
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'
```

If the directory already exists with the right mode and owner, the final command typically returns `ok`. If someone alters the directory permissions externally and you re-run it, the module restores desired state and reports `changed`. This is a practical demonstration of remediating **configuration drift**.

However, checking metadata and facts does not yet prove the website serves the expected content over the user network. When needed, add an appropriate HTTP check from a host with network reachability to the service, alongside monitoring Nginx logs and firewall rules.

## 7. Reading Ad Hoc Output and Understanding Idempotence

Ansible typically prints output **per host**. Abbreviated illustrative example:

```text
web01 | SUCCESS => {
    "changed": false
}
web02 | CHANGED => {
    "changed": true
}
```

This is an **illustrative** example, not output captured from real servers. Key statuses:

| Status | Practical Meaning |
| --- | --- |
| `SUCCESS` with `changed: false` | Task succeeded and the module reported no changes |
| `CHANGED` with `changed: true` | Task succeeded and the module reported changes |
| `FAILED` | Module ran but encountered an error, such as missing permissions, non-existent package, or invalid arguments |
| `UNREACHABLE` | Required connection to the host could not be established, e.g., wrong SSH user, firewall, or DNS |
| `SKIPPED` | Can appear when a module/task is skipped, e.g., due to check mode or module logic |

**Idempotence** means repeating an operation under identical conditions causes no further unnecessary changes once the target state is reached. State-based modules like `apt`/`file`/`copy`/`service` are designed to support this model. However, never assume every module, parameter, or ad hoc command is idempotent: `state=restarted` actively restarts, `command`/`shell` can repeat actions, and external inputs may change between runs.

Terminal colors or summary labels are only indicators. To verify real outcomes, inspect the actual files, packages, services, and application functionality.

## 8. Controlling Changes Before Running Across Many Machines

Ad hoc commands are fast, yet a single command can touch many hosts. A concise operational workflow prevents mis-scoped execution:

1. **Verify inventory and groups**: run `ansible-inventory --graph`; explicitly distinguish `dev`/`staging`/`production`.
2. **Test on a single host**: use `--limit`, especially for permission, package, and service changes.
3. **Simulate when supported**: combine `--check` and `--diff` for file/package changes; consider secret exposure risks in diff output.
4. **Roll out in small batches**: lower `-f` or pick explicit host lists for easier observation.
5. **Verify post-conditions**: inspect actual package, file, service, and application state; record commands, results, and configuration versions in your workflow.

Example limiting parallel host execution:

```bash
ansible -i inventory.ini web -b -f 2 \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

`-f 2` limits parallelism; it is **not** a rolling deployment mechanism that stops automatically after each host. If you need halting on failure, automated health checks between batches, and staged approvals, move to a playbook with `serial`, error-handling strategies, and an appropriate pipeline.

**Check mode limitations:** `--check` does not guarantee simulation for every module; some modules skip execution or cannot predict changes dependent on prior tasks. Test in a representative environment and inspect actual output before running in production.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | Check / Resolution |
| --- | --- | --- |
| `No hosts matched` | Wrong inventory, group pattern, or `--limit` filtered out all hosts | `ansible-inventory -i ... --graph`; check host/group names |
| `UNREACHABLE` | SSH key, DNS, firewall, user account, or host key issue | Verify connectivity and inventory variables before troubleshooting modules |
| `sudo: a password is required` | Account needs a become password that was not provided | Check `become` config; use `-K` in authorized interactive sessions |
| `No module named ...` / module fails to run | Wrong FQCN, missing collection, missing Python, or missing dependency | Verify collection, managed node Python, and `ansible.builtin.ping` |
| `apt`/`dnf` fails | Wrong distro, unavailable package repo/network, or missing privileges | Confirm OS, package manager, repositories, and detailed error |
| `copy` reports `src` not found | File missing on control node or wrong working directory | Check `files/index.html` on the control node |
| `Permission denied` editing system files | Forgot `-b` or account lacks actual privileges | Check connection user and privilege escalation rights |
| Directory/file has unexpected permissions | Mode not declared explicitly, wrong owner/group | Use `file`/`stat`, declare exact mode/owner/group |
| `service` cannot find Nginx | Package not installed, wrong service name, or different init system | Check package installation and host's service manager |
| `reloaded` fails | Service does not support reload or config is invalid | Validate configuration syntax and service reload support |
| Re-runs still report `changed` | Inherently mutating task, changing inputs, or config drift | Inspect module/state, source files, repos, and environment vars |
| `--check` misses runtime failures | Check mode skips actual execution steps | Test on a staging host and verify after a real run |

Especially when seeing `FAILED` and `UNREACHABLE` across multiple hosts, do not blindly re-run against the entire group and ignore failures. Identify which hosts succeeded, which remain unchanged, and which were unreachable; then remediate carefully based on actual state.

## 10. When to Move to Playbooks and Roles?

An ad hoc command suits a single clear operation, whereas a workflow like "install package → create directory → copy config → validate → reload only if content changed" is already a multi-step process. Putting logic into a playbook defines ordering, enables peer review, and supports conditionals, handlers, and environment variables.

For instance, the four separate commands from the hands-on scenario can become a minimal playbook:

```yaml
---
- name: Configure Ubuntu web servers
  hosts: web
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Create demo directory
      ansible.builtin.file:
        path: /srv/ansible-demo
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Deploy HTML page from control node
      ansible.builtin.copy:
        src: files/index.html
        dest: /var/www/html/index.html
        owner: root
        group: root
        mode: "0644"

    - name: Ensure Nginx service is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

`files/index.html` must be placed where the playbook can find it, such as a `files/` directory next to the playbook. As a project spans multiple environments, parameterize with `group_vars`/`host_vars` and Jinja2 templates; encapsulate Nginx installation/configuration into a **role**, use collections when external modules or plugins are needed, and protect secrets with Vault or a secret manager.

Ad hoc commands and playbooks share the same Ansible modules. The core difference is **how operational procedures are described and preserved**: ad hoc suits short controlled tasks; playbooks are reviewable, reusable sources of truth that run automatically in CI/CD.

## 11. Self-Check Exercises

**Exercise 1 — Choose the right module.** You need to: (a) install the Nginx package on Ubuntu; (b) create `/srv/reports`; (c) copy a file from the control node to target hosts; (d) enable and start Nginx. For each step, state the module, state parameter, and when `-b` is required.

**Exercise 2 — Avoid targeting wrong hosts.** An inventory has `web` (10 machines) and `database` (3 machines). You only want to test installing Nginx on `web03`. Write the command using `-i`, the `web` pattern, and `--limit`; explain why `all` should not be used.

**Exercise 3 — Analyze results.** `web01` reports `ok`, `web02` reports `changed`, and `web03` reports `UNREACHABLE` when running `ansible.builtin.file`. What does each status mean? What must you verify before re-running?

**Exercise 4 — Preview before changing.** Write an `ansible.builtin.copy` command with `--check --diff` to preview copying `files/index.html` to `web01`; name one scenario where `--diff` should not be enabled.

**Exercise 5 — When to use a playbook.** You need to manage different Nginx config files for `dev` and `production`, reload Nginx only when the file changes, and keep deployment audit trails. Explain why a chain of ad hoc commands is harder to maintain than a playbook combining vars, templates, and handlers.

**Reference answers:** (1) `apt`, `file`, `copy`, and `service` respectively; elevated privileges are generally required when installing packages, writing system paths, or managing services. (2) Use `web --limit web03` to target only machines within that group. (3) `ok` means no change reported, `changed` means a change occurred, `UNREACHABLE` means connection failed; inspect SSH/inventory and actual host state. (4) `--diff` can expose sensitive data inside files. (5) Playbooks provide explicit ordering, environment variables, handler support, and reviewable change history.

## Summary

Ad hoc commands allow Ansible to quickly perform a single configuration management task across one or more hosts selected from an inventory. For **software packages**, prefer desired-state package modules; for **files**, use `file` for path attributes and `copy`/`template` for contents; for **services**, use `service` or `systemd_service` depending on the target system. Always verify target hosts, privilege escalation, preview changes where supported, and confirm actual state after execution. When a task evolves into a multi-step workflow, promote the tested operations into playbooks and roles for consistent operations, change control, and reusability in DevOps.
