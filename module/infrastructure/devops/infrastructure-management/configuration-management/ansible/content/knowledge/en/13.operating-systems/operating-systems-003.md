# Controlling Services with `service` or `systemd_service`

Background services are essential to Linux infrastructure: a web server must run to accept requests, a database must be ready for applications to access, and a monitoring agent must start at boot to report metrics. When managing machines with Ansible, you can control these services using two built-in modules: **`ansible.builtin.service`** and **`ansible.builtin.systemd_service`**.

The two modules serve closely related purposes but differ in specialization:

- **`ansible.builtin.service`** provides a generic interface for managing services across different init/service managers. It is typically the right choice when a playbook must run across multiple distributions or avoid relying exclusively on systemd.
- **`ansible.builtin.systemd_service`** interacts directly with systemd and provides systemd-specific operations such as reloading unit definitions, masking/unmasking units, or selecting a scope.

This lesson belongs to the **Operating Systems** chapter of the infrastructure configuration automation module with Ansible. You will learn running state vs. boot enablement, writing idempotent tasks, pairing services with handlers when configuration files change, choosing the right module, verifying privileges, and troubleshooting multi-host operations.

## 1. Linux Services and the Role of the Service Manager

A service is typically a background process providing a function, such as `nginx`, `sshd`, `cron`, or `postgresql`. The operating system needs a mechanism to manage service lifecycles: starting, stopping, monitoring, restarting on failure, and auto-starting at boot.

On many modern Linux distributions, **systemd** is the service manager. Unit files describe services and dependency relationships, usually located in directories such as `/etc/systemd/system` or unit directories installed by system packages. The `systemctl` command is the corresponding administrative interface.

Some systems or minimal environments may use SysVinit, OpenRC, or other mechanisms. `ansible.builtin.service` aims to provide a more unified control interface; `ansible.builtin.systemd_service` uses systemd's API/CLI and therefore requires a compatible systemd installation on the managed node.

| Concept | Meaning | Example |
| --- | --- | --- |
| Service manager | Component managing service lifecycles | systemd |
| Service/unit | Managed service object | `nginx.service`, `sshd.service` |
| Running state | Whether the service is currently running or stopped | `active`, `inactive` |
| Boot enablement | Whether the service is configured to start automatically at boot | `enabled`, `disabled` |
| Masked unit | Unit prevented from starting via systemd's masking mechanism | `masked` |
| Daemon reload | Instruct systemd to re-read unit definitions | `systemctl daemon-reload` |
| Restart | Stop and start the service again | `systemctl restart nginx` |
| Reload | Ask the service to reload its configuration if supported | `systemctl reload nginx` |

Distinguish between a **running service** and a **service enabled at boot**. A service can be running while disabled, or enabled while currently stopped. These two states are controlled by two separate Ansible parameters.

## 2. Choosing `service` or `systemd_service`

### 2.1. `ansible.builtin.service`: Generic Interface

Use `ansible.builtin.service` when you want playbooks with minimal dependency on a specific service manager:

```yaml
- name: Ensure web server is running and enabled at boot
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
  become: true
```

This module can work with multiple service managers through the appropriate mechanism on the host. Common parameters:

- `name`: name of the service to manage.
- `state`: target state, such as `started`, `stopped`, `restarted`, `reloaded`.
- `enabled`: whether to enable the service to start at boot.

`service` is a good choice when a single role must support operating systems with different service managers and only basic lifecycle operations are needed. However, the generic interface does not cover every systemd-specific capability.

### 2.2. `ansible.builtin.systemd_service`: Explicit systemd Control

When you know managed nodes run systemd and need systemd-specific features, use:

```yaml
- name: Ensure nginx is running on systemd
  ansible.builtin.systemd_service:
    name: nginx.service
    state: started
    enabled: true
  become: true
```

The exact FQCN is **`ansible.builtin.systemd_service`**. Older Ansible documentation may refer to `systemd`; prefer the full name matching your `ansible-core` version and verify with `ansible-doc`.

This module supports additional parameters such as:

- `daemon_reload`: instruct systemd to re-read unit files.
- `daemon_reexec`: instruct the systemd manager to re-execute itself when necessary.
- `masked`: mask or unmask a unit.
- `scope`: select `system`, `user`, or `global` depending on unit scope and privilege context.
- `no_block`: send the request without waiting for the service operation to complete in supported scenarios.

Do not pass systemd-specific parameters to `service` merely because the parameter name looks plausible. If a task requires `daemon_reload`, `masked`, or systemd scope management, choose `systemd_service`.

### 2.3. Decision Table

| Need | Appropriate choice |
| --- | --- |
| Start/stop a service with generic syntax across multiple systems | `ansible.builtin.service` |
| Ensure a service is running and enabled on systemd Linux | Either module can fit; choose based on the role's compatibility scope |
| Reload unit definitions after changing a unit file | `ansible.builtin.systemd_service` with `daemon_reload: true` |
| Mask/unmask a unit | `ansible.builtin.systemd_service` |
| Manage systemd user scope | `ansible.builtin.systemd_service` with `scope: user` and proper user environment |
| Single role supporting systemd Linux and other init systems | Usually prefer `service`, combined with variables/conditionals for platform differences |

You can check the service manager via facts:

```yaml
- name: Display service manager
  ansible.builtin.debug:
    var: ansible_facts['service_mgr']
```

This task requires facts to be gathered, e.g., `gather_facts: true`. `ansible_facts['service_mgr']` usually returns the manager name such as `systemd` on recognized systems. Do not assume every managed node uses systemd just because the control node does.

## 3. Controlling State with `state`

The `state` parameter describes the desired running state of the service.

| State | Meaning | Use case |
| --- | --- | --- |
| `started` | Service must be in running state | Ensure web server is ready |
| `stopped` | Service must be stopped | Stop a decommissioned service |
| `restarted` | Perform a restart operation | Force service to stop and start again |
| `reloaded` | Ask service to reload configuration if supported | Apply new configuration without a full restart |

### 3.1. `started` and `stopped` Are Idempotent

Example:

```yaml
- name: Ensure nginx is running
  ansible.builtin.service:
    name: nginx
    state: started
```

If nginx is stopped, the module starts it. If nginx is already running, the module typically needs no state change and the task reports `changed: false`.

Similarly:

```yaml
- name: Ensure legacy service is stopped
  ansible.builtin.service:
    name: legacy-agent
    state: stopped
```

If the service is already stopped, it does not need to be stopped again. This is an example of **idempotence**: the playbook describes the desired end state rather than issuing manual commands.

### 3.2. `restarted` and `reloaded` Differ

`restarted` requests restarting the service every time the task executes. Placed directly in a frequently run play, it will restart the service on every run even when configuration has not changed.

`reloaded` asks the service to reload its configuration as supported by the service manager/service. It does not necessarily mean every process restarts; a service may not support reload or may handle it in a service-specific way.

In infrastructure configuration, use a **handler** so reloads/restarts only occur when configuration files actually change, rather than running `restarted` on every execution.

### 3.3. Do Not Confuse Service State with Enablement State

```yaml
- name: Stop service while still allowing auto-start at boot
  ansible.builtin.service:
    name: nginx
    state: stopped
    enabled: true
  become: true
```

This is a completely valid state: nginx is currently stopped, yet configured to auto-start on the next boot. If the goal is to remove it from boot startup, explicitly set `enabled: false`:

```yaml
- name: Stop and disable nginx when no longer in use
  ansible.builtin.service:
    name: nginx
    state: stopped
    enabled: false
  become: true
```

Do not assume `state: stopped` automatically sets `enabled: false`; declare both according to operational requirements.

## 4. Enabling and Disabling Boot Startup with `enabled`

The `enabled` parameter manages whether the service is configured to start automatically when the operating system boots.

```yaml
- name: Enable boot startup for sshd
  ansible.builtin.service:
    name: sshd
    enabled: true
  become: true
```

```yaml
- name: Disable boot startup for demo service
  ansible.builtin.service:
    name: demo-agent
    enabled: false
  become: true
```

You do not have to include `state` in the task if you only want to adjust enablement; however, consider whether the running state should also be ensured at the same time. If you want the service both running and enabled at boot:

```yaml
- name: Run and enable cron
  ansible.builtin.service:
    name: cron
    state: started
    enabled: true
  become: true
```

Service names can differ across distributions—for instance `cron` vs. `crond`, or `ssh` vs. `sshd`. Verify actual unit names on each OS; never assume one service name applies to every platform.

## 5. Specific Features of `systemd_service`

### 5.1. `daemon_reload`: Reloading Unit Definitions

When you modify or install a systemd unit file, the systemd manager must be told to re-read unit definitions. That is the purpose of:

```yaml
- name: Reload systemd unit definitions
  ansible.builtin.systemd_service:
    daemon_reload: true
  become: true
```

`daemon_reload: true` corresponds to `systemctl daemon-reload`. It **is not equivalent to** reloading application configuration inside a service, nor does it automatically restart running services.

The typical sequence is:

1. Install or modify the unit file.
2. Call `daemon_reload: true` so systemd reads the updated definition.
3. Use `state: started`, `restarted`, or another action if the service lifecycle needs updating.

Example:

```yaml
- name: Install unit file for demo-worker
  ansible.builtin.copy:
    src: files/demo-worker.service
    dest: /etc/systemd/system/demo-worker.service
    owner: root
    group: root
    mode: "0644"
  notify: Reload systemd and restart demo-worker
  become: true

handlers:
  - name: Reload systemd and restart demo-worker
    ansible.builtin.systemd_service:
      name: demo-worker.service
      daemon_reload: true
      state: restarted
    become: true
```

In this example, the handler is only triggered when the `copy` task reports changed. When the handler runs, `daemon_reload` tells systemd to read the new unit before restarting.

### 5.2. `daemon_reexec` Is Not a Default Choice

`daemon_reexec: true` asks the systemd manager to re-execute itself. This is a specialized operation and should not be used instead of `daemon_reload` when simply editing unit files. Consult module/systemd documentation and distribution operating procedures before using it; unnecessary re-execution can cause disruption or make diagnosis harder.

### 5.3. Masking and Unmasking Units

Masking a unit prevents systemd from starting it by linking the unit to `/dev/null` within systemd's mechanism.

```yaml
- name: Block maintenance-tool service from starting
  ansible.builtin.systemd_service:
    name: maintenance-tool.service
    masked: true
    state: stopped
  become: true
```

Unmasking:

```yaml
- name: Allow maintenance-tool to start again
  ansible.builtin.systemd_service:
    name: maintenance-tool.service
    masked: false
  become: true
```

`masked: true` is stronger than `enabled: false`: disabling only removes boot auto-start configuration, whereas masking blocks normal start requests as well. Only mask when system policy requires it; it can break other services if the unit is used as a dependency.

### 5.4. Scopes: `system`, `user`, and `global`

`systemd_service` supports unit scopes:

- `system`: system-level units, usually the default; administration typically requires root privileges.
- `user`: user-manager units; the Ansible process needs a proper user session environment, usually involving `XDG_RUNTIME_DIR` and the user bus.
- `global`: enable/disable operations in the global user-manager scope as supported by systemd.

Illustrative example for a user service:

```yaml
- name: Ensure deploy user service is running
  ansible.builtin.systemd_service:
    name: sync-agent.service
    scope: user
    state: started
  become: false
  environment:
    XDG_RUNTIME_DIR: "/run/user/1001"
```

This example only works when the corresponding account's user manager already exists and has an active bus environment. Merely setting `XDG_RUNTIME_DIR` does not guarantee the user manager is ready; session configuration and user permissions must be verified. Do not move user-scope examples to production without understanding the user manager lifecycle.

### 5.5. `no_block` and Asynchronous State

`no_block: true` requests sending the unit management command without waiting for the job to complete in certain cases. The task may finish before the service actually reaches its final state. If subsequent tasks depend on the service being ready, you must add an appropriate check/wait step rather than assuming sending the command means the service is already running.

Do not use `no_block` to hide startup errors; unit logs and status still need to be inspected.

## 6. Pairing `copy`/`template` with Handlers

A common Ansible pattern is to **converge configuration to the desired state**, then reload/restart the service only when the configuration actually changes.

```yaml
---
- name: Configure nginx on web servers
  hosts: web
  become: true

  tasks:
    - name: Create nginx configuration file
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        validate: "nginx -t -c %s"
      notify: Validate and reload nginx

    - name: Ensure nginx is running and enabled
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Validate and reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Explanation:

- `template` renders Jinja2 on the control node and delivers the configuration file to the managed node.
- `validate` runs a syntax-check command through the module's mechanism before replacing the target file (`%s` represents the temporary file).
- `notify` triggers the handler when the task reports a change.
- Handlers run during the play's handler phase (unless `meta: flush_handlers` is used), and only run if notified.
- The `service` task ensures the service is running and enabled at boot, even when the configuration file did not change.

Here `state: reloaded` is used assuming nginx supports configuration reload. If the change requires restarting the entire process or the application does not support reload, choose `restarted` as needed. Do not restart out of habit; restarts can cause service interruption.

### 6.1. Handlers May Be Skipped When a Subsequent Task Fails

By default, if a task fails on a host after notifying a handler but before handlers run, the notified handler may not execute on that host. This means the file was changed while the service has not yet been reloaded.

For workflows that require a handler to run immediately after a group of tasks, consider `meta: flush_handlers`, but only when you understand the ordering and impact:

```yaml
- name: Run notified handlers immediately
  ansible.builtin.meta: flush_handlers
```

Do not scatter `flush_handlers` arbitrarily into every play; it changes when configuration takes effect and must be tested.

## 7. Administrative Privileges and System Status Verification

Controlling system services usually requires administrative privileges. In a playbook, `become: true` tells Ansible to elevate privileges for the task:

```yaml
- name: Manage service with administrative privileges
  ansible.builtin.systemd_service:
    name: nginx
    state: started
    enabled: true
  become: true
```

The SSH account must be granted appropriate sudo permissions. If sudo requires a password, you can run with `--ask-become-pass` (`-K`) per organizational policy. Never put sudo passwords in playbooks, inventories, or command lines in plaintext.

Useful read-only commands on a managed node:

```bash
systemctl status nginx
systemctl is-active nginx
systemctl is-enabled nginx
systemctl cat nginx
systemctl list-unit-files --type=service
journalctl -u nginx --no-pager -n 50
```

They help distinguish:

- Whether the service is currently running (`is-active`).
- Whether the service is enabled at boot (`is-enabled`).
- Where the actual unit definition is loaded from (`cat`).
- Whether recent logs show startup errors (`journalctl`).

On non-systemd hosts, `systemctl` is unavailable; inspect with the corresponding OS tool or use the appropriate `service` module.

### 7.1. Service Managers May Differ Between Hosts

When a role supports multiple operating systems, use facts and platform variables to choose the right module or service name. Example:

```yaml
- name: Display operating system and service manager
  ansible.builtin.debug:
    msg:
      distribution: "{{ ansible_facts['distribution'] }}"
      service_manager: "{{ ansible_facts['service_mgr'] | default('unknown') }}"
  when: ansible_facts is defined
```

Do not write systemd tasks for every host merely because a few hosts use systemd. If incompatible systems exist, separate tasks with conditionals or design the role around platform capabilities.

## 8. Validating Changes with Check Mode and Reading Results

Both `ansible.builtin.service` and `ansible.builtin.systemd_service` support check mode per module documentation; however, simulated results still depend on current state, platform, and specific operation.

Example:

```bash
ansible-playbook -i inventory.ini service.yml \
  --limit web01 --check --diff
```

When reading results, pay attention to:

| Result | Meaning |
| --- | --- |
| `ok`, `changed: false` | State already matches or the task needs no changes |
| `changed: true` in check mode | Ansible predicts a change based on the module's simulation capability |
| `failed: true` | Module could not satisfy the requirement; check `msg` and system conditions |
| `UNREACHABLE` | Ansible could not connect to the host; cannot conclude the service is in the wrong state |

`--check` cannot prove a service will actually start cleanly, because simulation does not start the process. `--diff` is generally more useful for `template`/`copy` files; service modules do not necessarily output diff content.

Safe workflow:

1. Verify inventory and host patterns.
2. Verify the exact service/unit name for each distribution.
3. Run `--syntax-check` and `--list-hosts`.
4. Run check mode on a single host or lab VM.
5. Review impacts: start/stop/restart, enable/disable, mask, and dependencies.
6. Run for real on a small scope; re-check `systemctl is-active`, `is-enabled`, and logs.
7. Expand to remaining groups once state is confirmed.

## 9. Practice Lab: Managing a systemd Service

This lab requires a **test Linux VM running systemd** and an account with sudo access. Use a built-in, low-impact service like `cron` or a prepared demo service. Service names vary by distribution; for example, Ubuntu typically uses `cron`, while some other systems use `crond`.

Do not run the lab on production hosts or critical services without authorization.

### 9.1. Inventory

```ini
[lab]
lab01 ansible_host=192.0.2.31 ansible_user=deploy ansible_become=true
```

The address `192.0.2.31` is for documentation only. Replace it with your VM address, SSH key configuration, and valid sudo permissions.

### 9.2. Playbook `service.yml`

Example for an Ubuntu host using the `cron` service:

```yaml
---
- name: Ensure cron is running and enabled at boot
  hosts: lab
  gather_facts: true
  become: true

  tasks:
    - name: Show service manager
      ansible.builtin.debug:
        var: ansible_facts['service_mgr']

    - name: Ensure cron is running and enabled
      ansible.builtin.service:
        name: cron
        state: started
        enabled: true

    - name: Collect state after managing service
      ansible.builtin.command:
        argv:
          - systemctl
          - is-active
          - cron
      register: cron_active
      changed_when: false
      when: ansible_facts['service_mgr'] == 'systemd'

    - name: Confirm cron is active
      ansible.builtin.assert:
        that:
          - cron_active.rc == 0
      when: ansible_facts['service_mgr'] == 'systemd'
```

The `command` task is purely read-only to check status after the service management module runs. `changed_when: false` explicitly marks that this verification task does not intend to alter state. If using a distribution whose service name is `crond`, adjust the service name accordingly.

### 9.3. Pre-Checks and Execution

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini service.yml --syntax-check
ansible-playbook -i inventory.ini service.yml --list-hosts
ansible-playbook -i inventory.ini service.yml --limit lab01 --check
```

After verifying the host and impact, run for real in the lab VM:

```bash
ansible-playbook -i inventory.ini service.yml --limit lab01
```

Expected result: the service is `active` and configured `enabled`. The `assert` task must succeed if `systemctl is-active cron` returns exit code 0.

### 9.4. Observing Idempotence

Re-run:

```bash
ansible-playbook -i inventory.ini service.yml --limit lab01
```

If the service remains running and enabled, the `service` task usually reports `changed: false`. This shows the module manages the desired state rather than restarting unconditionally.

If you want to try the dedicated systemd module, replace the service task with:

```yaml
- name: Ensure cron is running using systemd_service
  ansible.builtin.systemd_service:
    name: cron.service
    state: started
    enabled: true
```

Only use this variant when the host actually runs systemd and the unit name is exact. Do not run both tasks side by side to manage the same service without a distinct purpose.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| `Could not find the requested service` | Wrong service name, package not installed, unit missing | Check `systemctl list-unit-files`, `cron`/`crond` naming, package, and unit |
| `System has not been booted with systemd` | Host/container does not use systemd as PID 1 or lacks systemd support | Check service manager; use module/approach suited to the environment |
| `Failed to connect to bus` | systemd user/system bus unavailable, wrong scope or session | Inspect bus, `XDG_RUNTIME_DIR`, permissions, and user manager context |
| `Permission denied` on start/stop | Insufficient administrative privileges | Use `become: true` if granted; check sudo policy |
| Unit file changed but systemd did not pick it up | Forgot daemon reload or file placed in wrong path | Use `ansible.builtin.systemd_service: daemon_reload: true`, check unit path |
| Service active but does not start at boot | `enabled` not set or unit has custom policy | Manage `enabled: true`; check `systemctl is-enabled` |
| Service enabled but not running | Enablement does not mean running state | Set both `state: started` and `enabled: true`; read journal |
| `reloaded` fails | Service does not support reload or unit is incompatible | Check service docs; use restart if operational requirements allow |
| Task reports changed on every run | Used `state: restarted` or task intentionally restarts every time | Switch to `started` to ensure running state; use handler for config-driven reload/restart |
| Handler did not run despite config change | Later task failed on host before handlers ran | Check notify/failure output; consider `flush_handlers` based on flow |
| Service name differs across OSes | Package/unit naming conventions vary by platform | Use facts and variables by distribution or group vars |
| `--check` passes but real service fails to come up | Check mode does not actually start the process | Test in lab, run controlled execution, and verify active/logs |
| Mask prevents service from starting | Unit is currently masked | Check `systemctl is-enabled`/unit state; unmask per policy before starting |

### 10.1. Ordered Diagnostic Workflow

```text
Did Ansible target the right managed host?
           |
           v
Which service manager does the host use?
           |
           v
Does the service/unit exist with the exact name?
           |
           v
Does the account have the required permissions?
           |
           v
Are state and enabled declared properly?
           |
           v
Does systemd need daemon_reload / unmask?
           |
           v
Read systemctl status and journalctl
```

When a service fails to start, do not repeatedly re-run restart tasks without reading logs. A service may fail to start due to bad configuration, a port already bound by another process, missing dependencies, permissions, or a missing environment file.

## 11. Design Conventions for Roles and Multi-OS Environments

In a service management role, separate **service name**, **desired state**, and **control mechanism** into semantic variables:

```yaml
# Example defaults/main.yml
---
app_service_name: nginx
app_service_state: started
app_service_enabled: true
app_service_action: service
```

In tasks:

```yaml
- name: Manage application service
  ansible.builtin.service:
    name: "{{ app_service_name }}"
    state: "{{ app_service_state }}"
    enabled: "{{ app_service_enabled }}"
  become: true
```

If a role needs systemd-specific features, structure conditional task branches using variables or facts:

```yaml
- name: Reload unit definitions if needed
  ansible.builtin.systemd_service:
    daemon_reload: true
  when:
    - ansible_facts['service_mgr'] == 'systemd'
    - app_unit_changed | default(false) | bool
  become: true
```

`app_unit_changed` can be a result explicitly designed from a copy/template task; never assume this variable automatically exists. In a well-structured role, required variables must have defaults or be validated before use.

Useful conventions:

- Do not hardcode `nginx` if the role is expected to support multiple OSes with different service names.
- Do not restart services on every run; use `started` to ensure running state and handlers to react to configuration changes.
- Only use `systemd_service` when systemd capabilities are needed or when deployment scope guarantees systemd.
- Separate system services and user services; do not use `scope: user` without ensuring the user manager exists.
- Verify the service manager and unit name on every supported OS group.
- Collect status after changes, read logs on errors, and scope rollouts with appropriate inventory/`serial` or `--limit`.

## 12. Self-Check Exercises

**Q1.** Do `state: started` and `enabled: true` mean the same thing?

**Answer:** No. `started` ensures the service is currently running; `enabled` configures automatic startup at boot. You may need both.

**Q2.** You just modified `/etc/systemd/system/demo.service`. Which operation tells systemd to re-read unit definitions?

**Answer:** Use `ansible.builtin.systemd_service` with `daemon_reload: true`. Then decide whether the service needs to be started or restarted.

**Q3.** When a role runs on both systemd Linux and another init system, which module is generally better suited for basic start/stop operations?

**Answer:** `ansible.builtin.service`, because it provides a generic interface. If systemd-specific features are required, branch by platform or use the dedicated systemd module on compatible hosts.

**Q4.** Why avoid placing `state: restarted` in a task that always runs?

**Answer:** Because it requests a restart every time the task runs, which can cause downtime and defeat idempotence. Use `state: started` for the desired state and a handler when configuration changes.

**Q5.** If a service reports active now but fails to start automatically after reboot, which parameter should you check?

**Answer:** Check `enabled` and `systemctl is-enabled`; running state and boot enablement are two separate states.

**Q6.** How does `masked: true` differ from `enabled: false`?

**Answer:** Disabling removes boot auto-start configuration; masking blocks normal start requests through systemd. Masking is stronger and must be used cautiously.

**Q7.** Does `--check` returning zero errors prove the service will start successfully?

**Answer:** No. Check mode only simulates within its capabilities; you must run for real in a controlled test environment and inspect status/logs.

## 13. Pre-Production Service Management Checklist

- [ ] Verified the exact service manager and unit name on each distribution.
- [ ] Selected `ansible.builtin.service` for generic needs or `ansible.builtin.systemd_service` when systemd features are required.
- [ ] Understood that current running state (`state`) and boot startup configuration (`enabled`) are distinct.
- [ ] Avoided `restarted` in routine tasks unless justified; preferred handlers triggered by config changes.
- [ ] Used `daemon_reload: true` when modifying unit files; distinguished this from reloading application configuration.
- [ ] Reviewed impacts of `masked`, `scope`, `no_block`, and `daemon_reexec` before using them.
- [ ] Confirmed account privileges, `become`, and sudo are configured per policy.
- [ ] Validated configuration before reloading/restarting and protected sensitive data in output/diff.
- [ ] Ran `--syntax-check`, reviewed `--list-hosts`, and tested `--check` on a narrow scope.
- [ ] After real execution, verified active/enabled status and logs on the host rather than relying solely on Ansible task status.
- [ ] Tested on a single host/lab and confirmed no dependency breakage before deploying across multiple hosts.

**Key takeaway:** `ansible.builtin.service` fits portable service lifecycle operations; `ansible.builtin.systemd_service` is for systemd-specific capabilities such as daemon reload, masking, and scopes. Properly combining `state`, `enabled`, handlers, administrative privileges, and post-deployment checks keeps services stable, idempotent, and consistent across hosts.
