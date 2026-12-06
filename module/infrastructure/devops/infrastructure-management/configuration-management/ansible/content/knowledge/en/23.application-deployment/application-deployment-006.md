# Managing Application Services with systemd and Handlers

After Ansible installs application code, libraries, and configuration files, the system still must **start the right process, restart automatically on boot, and apply changes in a controlled manner**. On many modern Linux machines, the service lifecycle manager is **systemd**. In Ansible, the `ansible.builtin.systemd_service` module and the **handlers** mechanism manage systemd declaratively while avoiding unnecessary restarts.

This lesson belongs to the **Application Deployment** chapter in the Ansible infrastructure configuration automation track. It connects inventories, playbooks, roles, Jinja2 templates, privilege escalation, and change validation for consistent multi-host operations.

After this lesson, you will be able to create application unit files, ensure services are running and enabled at boot, distinguish restart from reload, notify handlers when configs change, verify service readiness, and troubleshoot common systemd issues.

## 1. Which Parts Do systemd and Ansible Handle?

**systemd** is the init and service manager on Linux distributions that use systemd. It reads **unit** definitions such as `.service`, monitors process state, handles startup ordering, and logs via the journal. A `.service` unit typically defines the command to run, execution user, restart policy, and relationships with other units.

**Ansible** connects to hosts via the inventory and applies desired changes: installing the application, deploying unit files, instructing systemd to reload unit definitions, and managing service state.

```mermaid
flowchart TD
    A["Inventory selects hosts"] --> B["Playbook / role deploys"]
    B --> C["Render unit and config templates"]
    C --> D{"Did files change?"}
    D -- "Yes" --> E["Notify handler"]
    D -- "No" --> F["No file-triggered restart needed"]
    E --> G["systemd reloads unit / restarts service"]
    F --> H["Ensure enabled + started"]
    G --> H
    H --> I["Check readiness / health"]
```

**Key difference to remember:** `enabled: true` manages **automatic startup at boot**, whereas `state: started` manages **whether the service is running at execution time**. A service can be running without being enabled, or enabled yet stopped due to an error.

## 2. System Operations: `systemctl` and Ansible Modules

When operating manually on a Linux machine running systemd, you commonly encounter:

| Goal | `systemctl` Command | Ansible Representation |
| --- | --- | --- |
| Enable on boot | `systemctl enable demo-webapp.service` | `enabled: true` |
| Ensure running | `systemctl start demo-webapp.service` | `state: started` |
| Ensure stopped | `systemctl stop demo-webapp.service` | `state: stopped` |
| Restart | `systemctl restart demo-webapp.service` | `state: restarted` |
| Ask service to reload config | `systemctl reload demo-webapp.service` | `state: reloaded` |
| Reload unit definitions | `systemctl daemon-reload` | `daemon_reload: true` |

In playbooks, use the dedicated module:

```yaml
- name: Ensure application is enabled and running
  ansible.builtin.systemd_service:
    name: demo-webapp.service
    enabled: true
    state: started
```

Important distinctions:

- `state: started` and `state: stopped` are **idempotent** with respect to state: if the service is already in the desired state, Ansible does not try to start or stop it again.
- `state: restarted` actively triggers a restart **every time the task executes**. Placed directly in always-running tasks, the service restarts even when no file changed.
- `state: reloaded` actively requests a reload and requires application support. On current module versions, a reload may also start a stopped service; do not use it as a substitute for explicit start/stop policy checks.
- `daemon_reload: true` asks systemd to **re-read unit definition files**. It **does not mean** the service reloaded its application configuration or restarted.
- `enabled: true` and `state: started` are independent properties; both are usually declared when you want the service running now and after reboots.

The full module name is `ansible.builtin.systemd_service`. In older documentation you will see `ansible.builtin.systemd`, which is a compatibility alias for the module. When building projects, check the Ansible Core version on your controller and use explicit FQCNs.

### When to Use `service` Instead of `systemd_service`?

`ansible.builtin.service` provides a generic interface across multiple service managers. If your infrastructure **definitely runs systemd** and needs `daemon_reload`, `masked`, `scope`, or systemd-specific features, use `ansible.builtin.systemd_service`. If you must support different init systems, `ansible.builtin.service` may be preferable for basic operations.

## 3. Understanding `.service` Unit Files

Administrator-deployed systemd units typically live at:

```text
/etc/systemd/system/demo-webapp.service
```

Minimal example:

```ini
[Unit]
Description=Demo web application
After=network.target

[Service]
Type=simple
User=demoapp
Group=demoapp
WorkingDirectory=/srv/demo-webapp/public
ExecStart=/usr/bin/python3 -m http.server 8088 --bind 127.0.0.1 --directory /srv/demo-webapp/public
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Key fields:

| Field | Meaning | Notes |
| --- | --- | --- |
| `Description` | Descriptive unit name | Helps when inspecting status and logs |
| `After=network.target` | Startup **ordering** after the network unit | Does not guarantee external network or DNS is ready |
| `Type=simple` | systemd treats the `ExecStart` process as main | Fits foreground applications |
| `User`, `Group` | Least-privilege account running the app | Never run every application as root |
| `WorkingDirectory` | Working directory for the process | Must exist and be accessible |
| `ExecStart` | Executable and arguments to run | Use valid executable path on the host |
| `Restart=on-failure` | systemd restarts if the process fails per policy | Does not guarantee full application recovery |
| `WantedBy=multi-user.target` | Target link created when unit is enabled | Takes effect only when unit is enabled |

This snippet uses Python's built-in HTTP server solely to **illustrate process management**. It binds only to `127.0.0.1` and **is not a production web server**. Real applications need proper executables, secret handling, logging, readiness checks, and resource limits.

**Common misconceptions:**

- `After=` specifies relative ordering only; to pull another unit into a transaction, systemd also has dependencies like `Wants=` and `Requires=`. Do not set `Requires=network.target` and assume all network links are ready.
- `Restart=on-failure` is handled by **systemd** when a process crashes at runtime. **Handler restarts** are triggered by **Ansible** when a task reports a change. The two mechanisms serve different purposes.
- `ExecStart` is not an arbitrary shell command line; systemd parses the executable and arguments with its own rules. Do not rely on shell operators such as `&&` or shell expansions unless explicitly invoking a shell and accepting its risks.
- When updating a unit file on disk, systemd needs `daemon-reload` to pick up the new definition; when updating an application config file, reload or restart as supported by the application.

## 4. Organizing an Ansible Role for an Application Service

The following example targets **a Linux test machine with systemd and sudo privileges**, such as a Debian/Ubuntu VM under your control. The role uses Python's HTTP server so learners can observe systemd without packaging a large application.

Project structure:

```text
deployment-demo/
├── ansible.cfg
├── inventory.ini
├── deploy.yml
└── roles/
    └── demo_webapp/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            ├── demo-webapp.service.j2
            └── index.html.j2
```

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

**`inventory.ini`**, when running directly on a lab VM with systemd:

```ini
[web]
localhost ansible_connection=local
```

For a lab host connected over SSH, replace `localhost` with an appropriate hostname and `ansible_host`, configuring the account/SSH details in the inventory. **Do not test this role on a personal workstation or production server without reviewing the service units and paths it creates.**

**`roles/demo_webapp/defaults/main.yml`**

```yaml
---
demo_webapp_name: demo-webapp
demo_webapp_unit: demo-webapp.service
demo_webapp_user: demoapp
demo_webapp_directory: /srv/demo-webapp/public
demo_webapp_port: 8088
demo_webapp_title: Managed by Ansible
```

These variables form the **shared configuration contract**. Different environments can override `demo_webapp_port` or `demo_webapp_title` via `group_vars`, `host_vars`, or role parameters. When running multiple instances on one host, each instance needs a distinct unit name, directory, and port; this example intentionally deploys a single service.

### 4.1. Templating the systemd Unit with Jinja2

**`roles/demo_webapp/templates/demo-webapp.service.j2`**

```ini
[Unit]
Description={{ demo_webapp_name }} managed by Ansible
After=network.target

[Service]
Type=simple
User={{ demo_webapp_user }}
Group={{ demo_webapp_user }}
WorkingDirectory={{ demo_webapp_directory }}
ExecStart=/usr/bin/python3 -m http.server {{ demo_webapp_port }} --bind 127.0.0.1 --directory {{ demo_webapp_directory }}
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
```

The template parameterizes the application name, user, path, and port. The `ExecStart` example requires `/usr/bin/python3` to exist. For real applications, substitute the real executable command and verify paths across supported Linux distributions.

`NoNewPrivileges`, `PrivateTmp`, `ProtectHome`, and `ProtectSystem` demonstrate several systemd process sandboxing directives. Evaluate them against real application read/write paths, compatibility, and data locations; never blindly copy hardening directives from one service to another.

### 4.2. Templating Static Content

**`roles/demo_webapp/templates/index.html.j2`**

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Demo Webapp</title></head>
<body>
  <h1>{{ demo_webapp_title | e }}</h1>
  <p>Application deployed with Ansible.</p>
</body>
</html>
```

HTML is rendered on the target. In Python's HTTP server, changing `index.html` **does not require restarting the service**, because each request reads the file on disk. That is why we notify the handler only when the **unit definition** changes; for real apps, identify which config files require a restart, which support reload, and which take effect per request.

## 5. Deployment Tasks in the Role

**`roles/demo_webapp/tasks/main.yml`**

```yaml
---
- name: Validate service port is in range
  ansible.builtin.assert:
    that:
      - demo_webapp_port | int >= 1
      - demo_webapp_port | int <= 65535
    fail_msg: "demo_webapp_port must be between 1 and 65535"

- name: Ensure Python 3 is present on test host
  ansible.builtin.package:
    name: python3
    state: present

- name: Create service group
  ansible.builtin.group:
    name: "{{ demo_webapp_user }}"
    system: true

- name: Create non-login service user
  ansible.builtin.user:
    name: "{{ demo_webapp_user }}"
    group: "{{ demo_webapp_user }}"
    system: true
    create_home: false
    shell: /usr/sbin/nologin

- name: Create content directory
  ansible.builtin.file:
    path: "{{ demo_webapp_directory }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render demo page
  ansible.builtin.template:
    src: index.html.j2
    dest: "{{ demo_webapp_directory }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Render systemd unit
  ansible.builtin.template:
    src: demo-webapp.service.j2
    dest: "/etc/systemd/system/{{ demo_webapp_unit }}"
    owner: root
    group: root
    mode: "0644"
  register: demo_webapp_unit_result
  notify: Restart demo webapp

- name: Reload systemd when unit file changed
  ansible.builtin.systemd_service:
    daemon_reload: true
  when: demo_webapp_unit_result.changed

- name: Ensure service is enabled and running
  ansible.builtin.systemd_service:
    name: "{{ demo_webapp_unit }}"
    enabled: true
    state: started
```

This ordering is deliberate:

1. **Validate inputs** before creating resources.
2. **Prepare runtime, group, and least-privilege user** for the service.
3. **Place application content and unit file** at their target paths.
4. **Run `daemon_reload` when the unit changes**, ensuring systemd sees the new definition before start/enable.
5. **Ensure the service is running and enabled** idempotently.

`register: demo_webapp_unit_result` captures the template task result. Its `changed` attribute indicates whether the unit file on the host differed from the rendered output. That avoids reloading systemd on every run just because the task exists in the playbook.

On the very first run, the new unit appears, so the template task fires `notify` and the handler executes later. `state: started` may have already started the service before the handler runs; an extra restart on initial installation is acceptable in this demo. For services requiring minimal disruption, coordinate tasks to avoid redundant restarts during initial setup.

> This example assumes a Linux test host with systemd, Python 3, and Debian/Ubuntu-style `/usr/sbin/nologin`. On other distributions, verify the shell path, package name, and systemd availability before running.

## 6. Creating a Handler to Restart on Change

**`roles/demo_webapp/handlers/main.yml`**

```yaml
---
- name: Restart demo webapp
  ansible.builtin.systemd_service:
    name: "{{ demo_webapp_unit }}"
    daemon_reload: true
    state: restarted
```

In the tasks file, the line:

```yaml
notify: Restart demo webapp
```

queues a notification to the handler **when the template task reports `changed: true`**. Ansible does not run the handler immediately on the `notify` line; it **queues the handler** and executes it at the appropriate handler flush point in the play.

### Why Are Handlers Ideal for Restarts?

Compare two approaches:

**Approach that restarts on every run:**

```yaml
- name: Restart app unconditionally every time
  ansible.builtin.systemd_service:
    name: demo-webapp.service
    state: restarted
```

**Approach that restarts only after relevant changes:**

```yaml
- name: Render application unit
  ansible.builtin.template:
    src: demo-webapp.service.j2
    dest: /etc/systemd/system/demo-webapp.service
    mode: "0644"
  notify: Restart demo webapp
```

With the second approach, when the unit has not changed, `template` reports `ok` and the handler **is not notified**. This keeps repeated playbook runs stable, reduces disruption, and avoids cascading restarts across hosts.

Also remember that a handler notified multiple times before the same flush point generally **runs only once per host in that flush**. This deduplication means multiple config file edits trigger only one restart cycle.

### Common Misconceptions About Handlers

- Handlers only trigger if the notifying task actually reports `changed`. A failed or skipped task does not notify.
- Multiple tasks can `notify` the same handler; Ansible coalesces notifications within the same flush phase.
- **Handler execution order** follows the order **handlers are defined**, not the order of `notify` lines in tasks.
- Handlers run per host in the play and respect that host's execution outcome. If a host fails before the flush point, its handlers may be skipped; `force_handlers: true` can be evaluated in that case, though it cannot recover from a lost connection or an error preventing handler execution.
- If a role is included/imported multiple times, avoid ambiguous handler names. Use descriptive names or `listen` to decouple event topics from task names.

## 7. Using `listen` to Group Multiple Handlers by Event

When a configuration change requires **multiple distinct actions**, notify a logical topic. For example, suppose a service has an independent config reload mechanism:

```yaml
# tasks/main.yml
- name: Render application config
  ansible.builtin.template:
    src: app.yml.j2
    dest: /etc/example-app/app.yml
    mode: "0640"
  notify: Apply example app config
```

```yaml
# handlers/main.yml
- name: Validate config syntax
  ansible.builtin.command:
    cmd: /usr/local/bin/example-app --check-config /etc/example-app/app.yml
  changed_when: false
  listen: Apply example app config

- name: Reload example app
  ansible.builtin.systemd_service:
    name: example-app.service
    state: reloaded
  listen: Apply example app config
```

Here, notifying `Apply example app config` triggers both handlers listening to that topic. Actual execution order follows their definition order in the file/role, placing syntax validation before reload.

**Preconditions for this example:** `/usr/local/bin/example-app --check-config` and `systemctl reload example-app.service` must genuinely be supported by the application. This snippet shows orchestration structure, not commands built into every application. The second handler should be used only when the unit supports reloading (typically via `ExecReload` or systemd support for that unit type).

If syntax validation fails, the reload handler cannot be assumed to have run cleanly. In production, validate syntax **before replacing the live file** (for example via `template`'s `validate` option when suitable) so broken config never lands on disk even if reload never happens.

### Pre-Write Validation Using `template.validate`

For applications that provide a command to check a config file at an arbitrary path:

```yaml
- name: Render and validate config before replacing
  ansible.builtin.template:
    src: app.yml.j2
    dest: /etc/example-app/app.yml
    mode: "0640"
    validate: "/usr/local/bin/example-app --check-config %s"
  notify: Apply example app config
```

Ansible substitutes `%s` with the path to the rendered temporary file, runs the check, and replaces the destination file only if validation succeeds. This requires a checker accepting that invocation pattern without relying on hardcoded config paths. Do not copy `validate` blindly when an application lacks an equivalent validation command.

## 8. When to Use `restart`, `reload`, and `daemon-reload`?

These three operations are often confused:

| Change | Action Potentially Needed | Why |
| --- | --- | --- |
| Edited `/etc/systemd/system/example.service` | `daemon_reload`, then restart if running process must pick up changes | systemd must load the new unit; existing processes do not change command or env automatically |
| Edited app config file and app supports reload | `state: reloaded` or supported reload command | Re-reads config without necessarily stopping the process |
| Edited app config file without reload support | `state: restarted` | A new process must start to read the new config |
| Edited static content read per request | Usually no restart needed | Content is read directly from disk |
| Ensuring service runs after transient crash | `state: started` | Starts only if stopped |
| Want service to auto-start on reboot | `enabled: true` | Manages systemd startup links |

**Never guess reload support.** Many apps use custom reload signals or CLI commands, and not every unit defines `ExecReload`; read the application docs and actual unit file.

Example handler combining unit reload and service restart:

```yaml
- name: Restart example app after unit change
  ansible.builtin.systemd_service:
    name: example-app.service
    daemon_reload: true
    state: restarted
```

This fits when the **unit definition** changes. If only an application config file changed, `daemon_reload` is usually unnecessary; the handler should focus on restarting or reloading the service as appropriate.

## 9. Completing the Playbook and Verifying Service Readiness

**`deploy.yml`** below invokes the demo role and probes HTTP on each host:

```yaml
---
- name: Deploy demo service with systemd
  hosts: web
  become: true
  gather_facts: true

  roles:
    - role: demo_webapp

  post_tasks:
    - name: Wait for HTTP endpoint to respond
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_webapp_port }}/"
        status_code: 200
        return_content: false
      register: demo_webapp_health
      retries: 8
      delay: 2
      until: demo_webapp_health.status == 200
```

Because the role is declared statically under `roles:`, its defaults are accessible in the same play via normal role variable rules. If a project intentionally restricts exposure of role vars/defaults, move the check port into the play's variable contract or another public location.

**Why use `post_tasks`?** Ansible flushes notified handlers at synchronization points in the play, including after `roles`/`tasks` and before `post_tasks`. Thus, the HTTP probe in `post_tasks` runs **after the role's restart handler completes** in normal execution.

Run from `deployment-demo/` on a lab VM:

```bash
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --check --diff
ansible-playbook -i inventory.ini deploy.yml --ask-become-pass
```

The third command performs a **real deployment**, creating the user/group, installing packages, writing files to `/srv` and `/etc/systemd/system`, and managing systemd on the target host. Run it only on a lab machine you are authorized to modify. Depending on sudo settings, `--ask-become-pass` may or may not be required.

> Under `--check`, missing resources (user, directory, unit) can prevent subsequent tasks from running as they would in a real execution. HTTP health checks may also fail if the service is not yet installed. For this lab, run syntax checks first, test on a dedicated VM, and evaluate task outputs individually; check mode does not replace integration testing.

After a real role run, expected state:

- `demo-webapp.service` exists under `/etc/systemd/system`.
- The service is running, enabled, and listening only on loopback port `8088`.
- Requesting `http://127.0.0.1:8088/` from the host returns HTTP 200.
- Re-running the playbook with unchanged data triggers no restart because the unit did not change.

### Distinguishing Running from Ready

`state: started` means systemd processed the start request and reports the corresponding state. It **is not a functional check** that the application is ready to serve traffic. A process may be active while its endpoint is not listening yet, database connections fail, or initialization is incomplete.

Therefore, after handlers run, perform an appropriate readiness check: HTTP status, TCP port, API query, or app CLI check. The `uri` task above runs **on the target host** by default against local loopback; health checks from a load balancer or user network can yield different results.

## 10. Checking Status and Logs When Troubleshooting

On a systemd host, read-only inspection commands are very helpful:

```bash
systemctl status demo-webapp.service
systemctl is-active demo-webapp.service
systemctl is-enabled demo-webapp.service
systemctl cat demo-webapp.service
systemctl show demo-webapp.service -p MainPID -p ActiveState -p SubState
journalctl -u demo-webapp.service -n 100 --no-pager
```

Each answers a different question:

| Tool | Purpose |
| --- | --- |
| `systemctl status` | Overall status, PID, recent errors |
| `systemctl is-active` | Whether unit is currently active |
| `systemctl is-enabled` | Whether unit is enabled for startup |
| `systemctl cat` | Unit content and drop-ins currently seen by systemd |
| `systemctl show` | Property-formatted state for diagnostics/scripting |
| `journalctl -u` | Logs recorded for that unit |

If you updated the unit yet the service runs old arguments, check whether systemd ran `daemon-reload` and whether the service restarted. If the service fails to start, inspect the executable, user/group permissions, `WorkingDirectory`, config file paths, and port conflicts.

### Inspecting Service Status via Ansible

You can gather service metadata with a module:

```yaml
- name: Gather service facts
  ansible.builtin.service_facts:

- name: Verify demo service is running
  ansible.builtin.assert:
    that:
      - "'demo-webapp.service' in ansible_facts.services"
      - "ansible_facts.services['demo-webapp.service'].state == 'running'"
    fail_msg: "demo-webapp.service is not running"
```

Data returned by `service_facts` varies slightly by init system and unit state. When a role needs to verify the application **actually handles requests**, keep using HTTP/readiness probes as in Section 9.

### Updating Units: Checking Syntax Early

On systemd hosts with `systemd-analyze`, you can verify unit files after writing them:

```bash
systemd-analyze verify /etc/systemd/system/demo-webapp.service
```

This catches some syntax errors, unsupported directives, or invalid dependencies. It does not validate that the underlying application will run successfully. When considering `template`'s `validate` option for units, check whether the validation tool accepts temporary files at arbitrary paths.

## 11. Understanding Handler Flush Points and `flush_handlers`

An Ansible play can contain `pre_tasks`, `roles`, `tasks`, and `post_tasks`. Handlers run at defined **flush points**, typically:

1. After `pre_tasks`.
2. After `roles` and `tasks`.
3. After `post_tasks`.

If you must ensure pending handlers finish **immediately mid-task flow**, use:

```yaml
- name: Flush pending handlers now
  ansible.builtin.meta: flush_handlers

- name: Check service after changes
  ansible.builtin.uri:
    url: http://127.0.0.1:8088/
    status_code: 200
```

**Important:** `flush_handlers` runs **all pending notified handlers at that moment**, not only handlers from one specific role. In playbooks with multiple roles, coordinate mid-play flushes carefully to avoid restarting other services earlier than intended.

If an immediate mid-phase check is not required, placing health checks in `post_tasks` as shown earlier keeps the flow easier to reason about.

### When a Host Fails Mid-Play

By default, if a host fails a task after notifying a handler but before the flush point, handlers on that host may be skipped. A play can specify:

```yaml
- name: Deploy with forced handlers after task failure
  hosts: web
  become: true
  force_handlers: true

  roles:
    - role: demo_webapp
```

`force_handlers: true` tells Ansible to still attempt running already-notified handlers even if a host failed a task, provided the host remains reachable/executable. Enable it only after evaluating failure modes: restarting a service with a half-updated config can worsen an outage. For critical services, prefer atomic file updates, pre-replace config validation, and prepared rollbacks.

## 12. Multi-Host Deployment and Minimizing Disruption

When the same role runs against multiple hosts, handlers are tracked per host. Only hosts whose unit changed are notified; unchanged hosts are not restarted simply because the playbook ran.

Suppose the `web` group has three servers behind a load balancer. Do not restart all of them simultaneously while serving users. Ansible supports phased rollouts:

```yaml
---
- name: Deploy sequentially one host per batch
  hosts: web
  become: true
  serial: 1

  roles:
    - role: demo_webapp

  post_tasks:
    - name: Verify endpoint on newly updated host
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_webapp_port }}/"
        status_code: 200
      register: probe_result
      retries: 8
      delay: 2
      until: probe_result.status == 200
```

`serial: 1` limits hosts processed per batch. Combined with readiness probes, Ansible can stop before moving to the next host if a batch fails.

This alone **is not enough to claim zero-downtime deployment**. Protecting production traffic also requires load balancer integration/connection draining, external health checks, capacity margins to keep enough healthy instances online, backward compatibility between app versions, and careful data management.

Across dev, staging, and production, share the same roles/playbooks and separate values like `demo_webapp_port`, resource limits, build paths, and endpoints in each environment's inventory `group_vars`/`host_vars`.

**For application secrets**, prefer Ansible Vault or an appropriate secret manager. Never put tokens/passwords into `Description`, visible `ExecStart` arguments, or public unit templates for convenience. When secrets must live in config files, enforce file permissions, log masking, and rotation schedules; disable `--diff` on tasks that could leak secrets.

## 13. Distinguishing systemd System Services and User Services

The main example creates a **system service** under `/etc/systemd/system`. This service type is managed by the system-level systemd manager; tasks usually need `become: true` to write files and manage units.

systemd also supports **user services**, typically placed under `~/.config/systemd/user/`, running under a user's manager. Ansible can manage them with:

```yaml
- name: Manage unit under user manager
  ansible.builtin.systemd_service:
    name: example-user-app.service
    scope: user
    state: started
```

This snippet **is not a standalone playbook portable to every host**. Properly managing user services requires an active user manager/session, runtime variables such as `XDG_RUNTIME_DIR` in the right context, unit files in the proper location, and possibly lingering enabled if the service must outlive logout. Never mix `scope: user` with system service examples without explicitly verifying the account and session setup.

## 14. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `Unit ... not found` | Unit file in wrong location or systemd has not reloaded | Check `/etc/systemd/system`, `systemctl cat`, `daemon_reload` |
| Updated unit file but process uses old args | Only ran `daemon-reload` without restarting service | Notify handler and ensure restart runs at proper point |
| Service fails to start | Wrong `ExecStart`, missing binary, insufficient user permissions, missing directory | `systemctl status` and `journalctl -u` |
| Service active but website unresponsive | Still initializing, bound to wrong IP/port, dependency error | Probe with `uri`, check sockets and app logs |
| Re-running playbook restarts every host | `state: restarted` placed directly in an always-run task | Move restart into a handler triggered via `notify` |
| Config changed yet handler did not run | Task reported no change, misspelled `notify`, or task skipped | Inspect task result and handler / `listen` names |
| Handler skipped after mid-play error | Host failed before flush point | Review task order, error handling, and consider `force_handlers` |
| `reload` fails | Unit or application does not support reload | Check `ExecReload` and app docs; use restart if required |
| `enabled` true yet service is stopped | Enable affects boot only, not current runtime | Add `state: started` and readiness probe |
| Check mode differs from real run | Modules only simulate changes; new files/services do not exist yet | Run syntax check then test on an authorized VM/staging |
| Host uses a non-systemd init | systemd module incompatible with platform | Check actual init system; use `service` module for portability |
| Service cannot write files when hardened | Filesystem permissions or `ProtectSystem`/`ReadWritePaths` | Audit permissions, paths, and unit sandbox directives |

A systematic diagnostic flow asks in order: **does the unit exist → did systemd load the new definition → is the service running → are there errors in the journal → is the endpoint ready?** This avoids confusing unit file errors, execution errors, and application errors.

## 15. Pre-Production Checklist

Before expanding changes to live services, confirm:

1. **Inventory and hosts:** run `--list-hosts`, inspect targeted groups, and use `--limit` when needed.
2. **Execution privileges:** verify SSH user, `become`, and write access to `/etc/systemd/system`.
3. **Version, binary, unit:** ensure `ExecStart` paths are accurate, runtime is installed, and unit directives match the distro and systemd version.
4. **Idempotency:** confirm re-running the playbook does not restart the service when configs are unchanged.
5. **Config/secret separation:** use templates with explicit variables; protect Vault/secret stores and avoid logging/diffing secrets.
6. **Restart timing:** notify handlers only for files truly needing reload/restart, and ensure handlers flush before health checks.
7. **Blast radius limits:** test in staging, use `serial`/`--limit`, and coordinate load balancers when handling live traffic.
8. **Post-check and rollback:** verify health from the user perspective, retain previous artifacts/configs, and keep a recovery plan.

Example pre-flight commands on a real inventory:

```bash
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --check --diff
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --limit stg-web-01
```

The final command **runs for real** on `stg-web-01` if deployment prerequisites are met. For production, switch inventories and scope hosts per approved change procedures; never assume rolling back to an older role version alone reverts changes that already modified data or schemas.

## 16. Hands-On Exercises

**Exercise 1 — State and enable.** On a lab VM with systemd, use `ansible.builtin.systemd_service` to ensure `demo-webapp.service` has `enabled: true` and `state: started`. Use `systemctl is-active` and `is-enabled` to confirm both properties.

**Exercise 2 — Observing handlers.** Run the playbook twice with identical parameters. Compare template task and handler results; explain why the second run avoids restarting when the unit file is unchanged.

**Exercise 3 — Changing port via variable.** Pass `demo_webapp_port: 8090` from the lab inventory. Observe the unit template report changed, the daemon-reload task execute, and the restart handler get notified. Verify HTTP on the new port after handlers run.

**Exercise 4 — Static content without restart.** Change `demo_webapp_title` and re-run. Verify the page updates while the unit stays unchanged, so the restart handler is not invoked solely because HTML changed.

**Exercise 5 — Comparing reload and restart.** Write a test unit that properly supports reload; update a config via template and attach a reload handler. Explain why a unit without a reload mechanism cannot simply swap `state: restarted` for `state: reloaded`.

**Exercise 6 — Conditional post-check.** Add `uri` with `retries`, `delay`, and `until`. Simulate a service taking several seconds to become ready and observe how Ansible handles retries.

**Exercise 7 — Multi-host deployment.** With lab VMs in the `web` group, set `serial: 1` and modify a config variable. Observe hosts processed one batch at a time and handlers running only on hosts with changes.

### Self-Assessment Questions

1. How does `enabled: true` differ from `state: started`?
2. Why is `daemon_reload` required after editing a `.service` file, and why does it not replace restarting the application?
3. Under what condition does a `template` task send a notification to a handler?
4. If three tasks all notify the same handler before one flush point, how many times does the handler typically run per host?
5. Why does putting `state: restarted` in a normal task easily cause unnecessary downtime?
6. When should `state: reloaded` be used instead of `restarted`?
7. Why should HTTP readiness checks run after relevant handlers have executed?
8. How do the goals of a unit's `Restart=on-failure` and an Ansible restart handler differ?

## Key Takeaways

- **systemd** manages process lifecycle; **Ansible** declares units, service states, and change ordering across hosts.
- **`enabled: true`** ensures autostart at boot, while **`state: started`** ensures the service is running at deployment time.
- **`daemon_reload`** reloads unit definitions; **restart/reload** applies changes to running processes using mechanisms supported by the application.
- **`notify` and handlers** restart only when relevant tasks actually change, reducing disruption and keeping playbooks idempotent.
- **Health checks, journal logs, inventories, check mode, and phased rollouts** make service operations consistent, diagnosable, and safer.
