# Writing a Web Server Configuration Playbook with Templates and Handlers

A common day-to-day task for a DevOps engineer is bringing multiple web servers into an identical configuration: installing the web server, creating content directories, generating config files from environment variables, starting the service, and reloading configuration only when changes occur. Doing this manually on each machine easily leads to wrong ports, wrong paths, forgotten service starts, or unnecessary restarts. **Ansible** lets you express the desired state in a playbook, reuse variables from inventory, render files with **Jinja2 templates**, and use **handlers** to apply changes cleanly.

This is a **Hands-on Practice** lesson in the Ansible infrastructure configuration management track. You will build a small yet fairly complete project to configure **Nginx on Debian/Ubuntu Linux machines**. The exercise ties together inventory, SSH, privilege escalation, playbooks, `apt`/`file`/`template`/`systemd_service` modules, Jinja2, handlers, pre-run checks, and idempotence verification.

**Target outcome:** after running the playbook on an authorized lab VM, Nginx serves an HTML page rendered from a template at `http://127.0.0.1:8081/` locally on the VM. Re-running with the same configuration will neither modify files nor reload the service. If the virtual host file changes, handlers validate Nginx syntax before reloading; if only the HTML content changes, Nginx does not need to reload.

> VM addresses and domain names in this guide are illustrative. Replace them with lab/staging resources you are authorized to administer. This lesson deliberately binds Nginx to `127.0.0.1` so it does not inadvertently expose a new service to external networks.

## 1. Objectives and Acceptance Criteria

After completing this lab, you should be able to:

1. Create an inventory with a `web` group and set environment variables in `group_vars`.
2. Write a playbook to install Nginx and ensure the service is `enabled` and `started`.
3. Use `ansible.builtin.template` to render both an Nginx virtual host file and an HTML page from Jinja2.
4. Use `notify` to trigger notifications **only when the Nginx configuration file changes**.
5. Use two handlers sharing a `listen` topic: validate with `nginx -t`, then reload the service.
6. Call `meta: flush_handlers` at the point where HTTP must be verified after configuration is applied.
7. Perform `--list-hosts`, `--syntax-check`, and `--check --diff` within appropriate scope, and run a canary first.
8. Run two passes with identical inputs to verify idempotence; simulate an HTML-only change and a port change to observe handlers.
9. Explain causes when Nginx fails to start, templates are not found, handlers do not run, or health checks fail.

Verifiable acceptance criteria:

| Criterion | Evidence |
| --- | --- |
| Inventory selects the right VM | `--list-hosts` output includes expected hosts and no out-of-scope hosts |
| Nginx installed | `apt` task succeeds and the package is actually present |
| Nginx managed by systemd | Service is `active` and `enabled` |
| Config and HTML files correct | Files created under `/etc/nginx/conf.d` and `/var/www/ansible-demo` |
| Port bound only to loopback | Nginx listens on `127.0.0.1:8081`, not on a public interface |
| Correct handler behavior | Virtual host changed → validate then reload; HTML-only → no reload |
| Web page responds | Loopback HTTP GET returns 200 and contains expected title |
| Re-run causes no changes | Second steady-state run has `failed=0` and in principle `changed=0` |
| Environment variables work | Changing group vars produces the expected difference in rendered templates |

## 2. Workflow Diagram from Inventory to Service

```mermaid
flowchart TD
    A["Inventory: web group and SSH addresses"] --> B["group_vars/web.yml: port, site title, path"]
    B --> C["Nginx configuration playbook"]
    C --> D["apt: Nginx is installed"]
    D --> E["file: document root exists"]
    E --> F["template: index.html and virtual host"]
    F --> G{"Virtual host changed?"}
    G -- "No" --> H["Do not notify handler"]
    G -- "Yes" --> I["Notify topic nginx_config_changed"]
    I --> J["Handler: nginx -t"]
    J --> K["Handler: reload Nginx"]
    H --> L["Ensure service started/enabled"]
    K --> M["GET localhost and assert"]
    L --> M
```

Key distinction: **templates create content on disk**, while **handlers ask the service to apply configuration**. These two actions can be orchestrated separately. Changing a file does not automatically reload Nginx; Ansible sends notifications only when a task has `notify` and reports `changed`.

This lab uses port `8081` instead of port 80 to reduce the chance of conflicting with Nginx's default site. The port binds strictly to loopback, so it cannot be reached directly from external machines via public IP. To view it from your management workstation, you can use SSH port forwarding after authenticating the host.

## 3. Prerequisites and Scope Limitations

You need:

- One or two **Debian/Ubuntu VMs** in a test environment reachable via SSH from the Ansible controller.
- On the controller: **Ansible Core**, OpenSSH client, and access to your lab repository.
- Managed nodes with compatible Python for running Ansible Linux modules, `apt` package manager, and systemd.
- A dedicated SSH account, such as `automation`, with `sudo/become` permissions to install packages and write to `/etc/nginx`.
- Valid Nginx package source and network reachability to the package repository when needed.
- Authorization to create files in `/etc/nginx/conf.d`, `/var/www`, and manage Nginx on a **lab VM**, not a production machine.

Scope:

- Configures **Nginx on Debian/Ubuntu**. CentOS/RHEL, Alpine, and Windows use different modules/paths/service conventions; do not run this example verbatim on those platforms.
- Deploys a static HTML page, without an application backend, HTTPS, or a database.
- Does not provision VMs, DNS, firewalls, or load balancers. Those layers must be managed separately to serve real users.
- Stores no secrets in templates; extending to HTTPS with private keys/certificates requires Vault or a secret manager.

**Note:** `ansible.builtin.apt` may refresh package metadata from repositories. If testing on a host without Internet access or using an internal repo, configure package sources beforehand. Do not alter mirrors or disable package signature verification just to make the lab run.

## 4. Practice Project Structure

Create a working directory `ansible-web-lab` and organize the files as follows:

```text
ansible-web-lab/
├── ansible.cfg
├── inventories/
│   └── staging/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
└── playbooks/
    ├── configure-web.yml
    └── templates/
        ├── nginx-site.conf.j2
        └── index.html.j2
```

Purpose:

- `ansible.cfg`: minimal controller configuration for the lab.
- `hosts.yml`: defines hosts belonging to the `web` group.
- `group_vars/web.yml`: shared data for the `web` group in staging.
- `configure-web.yml`: main playbook running state modules and defining handlers.
- `nginx-site.conf.j2`: virtual host configuration template.
- `index.html.j2`: HTML page template.

The `templates/` directory sits next to the playbook so `src: nginx-site.conf.j2` and `src: index.html.j2` work directly; Ansible searches for templates relative to the playbook or role. If converted into a role later, templates move under `roles/<role>/templates/`.

In practice, commit **non-sensitive** configuration files and templates to Git for review, diffing, and traceability. Do not commit SSH private keys, Vault passwords, tokens, or logs with internal details.

## 5. Configure the Ansible Controller

**`ansible.cfg`**

```ini
[defaults]
inventory = ./inventories/staging/hosts.yml
host_key_checking = True
timeout = 30
```

- `inventory` sets the default host source when running from the project directory.
- `host_key_checking = True` enforces SSH host identity checks; never disable this to bypass connection errors.
- `timeout` sets a reasonable connection timeout for the lab; it does not guarantee every module aborts within this duration.

When running from a different directory, the default config path may not load as expected; verify which `ansible.cfg` is active and pass `-i` explicitly when needed.

**Verify SSH host keys:** before the first connection, verify the host fingerprint through a trusted channel (VM console or provisioning workflow). Trust host keys only after verification; do not use `StrictHostKeyChecking=no` as a production workaround.

## 6. Write the `web` Group Inventory

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        web-lab-01:
          ansible_host: 192.0.2.31
        web-lab-02:
          ansible_host: 192.0.2.32
      vars:
        ansible_user: automation
        ansible_connection: ssh
```

`web-lab-01` and `web-lab-02` are host aliases. `ansible_host` specifies the SSH target address. The IPs `192.0.2.31`/`192.0.2.32` belong to the documentation test range and **are not real VM addresses**. To practice, replace them with the IPs or DNS names of staging machines you are authorized to manage.

Do not embed plaintext SSH or sudo passwords in YAML. Supply SSH keys from an agent/credential store, and provide privilege-escalation credentials per policy, such as prompting with `--ask-become-pass` in the lab if sudo requires a password.

To inspect the group without applying configuration:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts
```

The second command will work only after you create the playbook file in section 9.

## 7. Set Environment Variables with `group_vars`

**`inventories/staging/group_vars/web.yml`**

```yaml
---
nginx_listen_address: 127.0.0.1
nginx_listen_port: 8081
nginx_document_root: /var/www/ansible-demo
nginx_site_title: "Ansible Web Lab"
nginx_environment: staging
```

These variables are consumed by the playbook and templates:

| Variable | Lab Value | Purpose |
| --- | --- | --- |
| `nginx_listen_address` | `127.0.0.1` | Serves only on the VM loopback |
| `nginx_listen_port` | `8081` | HTTP port for the lab Nginx site |
| `nginx_document_root` | `/var/www/ansible-demo` | Directory holding HTML content |
| `nginx_site_title` | `Ansible Web Lab` | Page title rendered from template |
| `nginx_environment` | `staging` | Environment label shown on the HTML page |

Ansible loads `group_vars/web.yml` from the inventory directory structure when using this inventory. If switching to a production inventory, provide production data from its own variable source instead of editing staging defaults directly or mixing two environments in one file.

**Network security note:** binding to `127.0.0.1` is a safe lab choice. Before exposing Nginx on an external interface, make explicit decisions on bind IP, ingress, network ACLs, firewall rules, HTTPS, and access controls. Do not simply change `127.0.0.1` to `0.0.0.0` and assume the application is protected.

## 8. Write Two Jinja2 Template Files

### 8.1. Nginx Virtual Host Template

**`playbooks/templates/nginx-site.conf.j2`**

```nginx
# Managed by Ansible - do not edit directly on the host.
server {
    listen {{ nginx_listen_address }}:{{ nginx_listen_port }};
    server_name _;

    root {{ nginx_document_root }};
    index index.html;

    access_log /var/log/nginx/ansible-demo.access.log;
    error_log  /var/log/nginx/ansible-demo.error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

When rendered with the variables from section 7, the `listen` directive becomes:

```nginx
listen 127.0.0.1:8081;
```

And `root` points to `/var/www/ansible-demo`. Notice the two different syntaxes:

- `{{ nginx_listen_port }}` is **Jinja2**, evaluated by the controller before writing the file.
- `$uri` is an **Nginx variable**, preserved verbatim in the config file; it is not an Ansible variable.

On Debian/Ubuntu when installing Nginx from standard packages, `/etc/nginx/nginx.conf` includes `/etc/nginx/conf.d/*.conf` inside the `http` block. This lab relies on that package layout. If an image or application uses a custom Nginx configuration that does not include this directory, review the design rather than modifying system files in an uncontrolled way.

**Why use `conf.d` instead of `sites-available/sites-enabled`?** Both are realistic options. This lab uses a single `conf.d/ansible-demo.conf` file to focus on templates and handlers without needing extra symlink tasks. The default site (if present) normally listens on port 80; the lab site uses port 8081 to avoid conflict.

### 8.2. HTML Page Template

**`playbooks/templates/index.html.j2`**

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ nginx_site_title | e }}</title>
  </head>
  <body>
    <main>
      <h1>{{ nginx_site_title | e }}</h1>
      <p>Web server configured automatically by Ansible.</p>
      <p>Environment: {{ nginx_environment | e }}</p>
    </main>
  </body>
</html>
```

Jinja2's `e` (escape) filter encodes characters with special HTML meaning when interpolating text variables. This is a useful safeguard for HTML templates; it **does not mean external HTML input can be trusted blindly**.

When `nginx_site_title` or `nginx_environment` changes, the HTML template task reports `changed` if content differs. **Nginx does not need to reload** solely because static HTML changed: Nginx reads content files when serving requests. This illustrates attaching notifications strictly to the right resources.

## 9. Write the Complete Web Server Configuration Playbook

**`playbooks/configure-web.yml`**

```yaml
---
- name: Configure Nginx web lab to desired state
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  tasks:
    - name: Verify OS and deployment parameters
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
          - nginx_listen_port | int >= 1024
          - nginx_listen_port | int <= 65535
          - nginx_listen_address == '127.0.0.1'
          - nginx_document_root is string
          - nginx_document_root | length > 1
        fail_msg: >-
          This lab supports only Debian/Ubuntu, ports >= 1024,
          and loopback listen address 127.0.0.1.

    - name: Ensure Nginx package is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Create website document root
      ansible.builtin.file:
        path: "{{ nginx_document_root }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render HTML page from template
      ansible.builtin.template:
        src: index.html.j2
        dest: "{{ nginx_document_root }}/index.html"
        owner: root
        group: root
        mode: "0644"

    - name: Render Nginx virtual host from template
      ansible.builtin.template:
        src: nginx-site.conf.j2
        dest: /etc/nginx/conf.d/ansible-demo.conf
        owner: root
        group: root
        mode: "0644"
      notify: nginx_config_changed

    - name: Ensure Nginx starts at boot and is running
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Apply notified handlers before post-check
      ansible.builtin.meta: flush_handlers

    - name: Check HTTP response for lab site
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ nginx_listen_port }}/"
        method: GET
        status_code: 200
        return_content: true
      register: nginx_http
      retries: 5
      delay: 2
      until: (nginx_http.status | default(0)) == 200

    - name: Confirm HTML includes expected site title and environment
      ansible.builtin.assert:
        that:
          - nginx_site_title in (nginx_http.content | default(''))
          - nginx_environment in (nginx_http.content | default(''))
        fail_msg: "HTTP responded but did not contain expected content."

  handlers:
    - name: Validate Nginx configuration syntax
      ansible.builtin.command:
        argv:
          - /usr/sbin/nginx
          - -t
      changed_when: false
      listen: nginx_config_changed

    - name: Reload Nginx after configuration validates
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
      listen: nginx_config_changed
```

This playbook **makes real changes** to the VM: installing a package, creating files, enabling and starting a service. Run it only on authorized machines. On hosts where Nginx is already configured for other services, inspect first to avoid filename, port, or service policy conflicts.

### 9.1. Playbook Execution Flow

- `assert` checks Debian OS family and lab guardrails (high port, loopback address), preventing accidental runs on unsuitable hosts.
- `apt` ensures Nginx is present; `state: present` does not force package upgrades on every run.
- `file` ensures the document root exists with the right owner/mode.
- `template` creates the HTML page from `nginx_site_title` and `nginx_environment`; this task **does not notify reload**.
- The next `template` renders the virtual host file; this task **notifies topic `nginx_config_changed` if the file or managed attributes changed**.
- `systemd_service` ensures `nginx` is running and enabled at boot. `state: started` does not restart Nginx if it is already running.
- `meta: flush_handlers` runs pending notified handlers before the HTTP GET/health step.
- `uri` sends HTTP requests to **each VM's loopback** (since the task executes on the managed node, not delegated to the controller).
- The final `assert` confirms the response contains the expected title and environment.

`serial: 1` processes one host per batch, suitable for learning how to limit blast radius. **It does not drain hosts from a load balancer, guarantee HA, or automatically roll back**. Those capabilities must be added for production use cases.

### 9.2. Why Do Two Handlers Share `listen`?

There are **two handlers** listening on topic `nginx_config_changed`:

1. **Syntax check:** runs `/usr/sbin/nginx -t`, reporting `changed: false` since it is a read/check command.
2. **Service reload:** runs only after the validation handler succeeds, following definition order.

A task with `notify: nginx_config_changed` notifies all handlers matching that `listen` topic. At each flush point, handlers execute in **definition order**, not the order tasks sent notifications. A topic may be notified multiple times, yet each handler typically runs once per host per flush cycle.

If `nginx -t` fails on a host, the reload step is aborted and deployment fails; fix the template/syntax cause and re-run. **An invalid Nginx file may remain on disk even though reload did not execute**; do not mistake a handler rejecting reload for a file rollback.

### 9.3. Why Not Use `state: restarted` in Main Tasks?

Anti-pattern for recurring playbooks:

```yaml
- name: Restart Nginx on every run
  ansible.builtin.systemd_service:
    name: nginx
    state: restarted
```

That task restarts Nginx every time it runs, even when configuration has not changed. This causes unnecessary downtime and always reports `changed`.

In the main example:

- `state: started` establishes the baseline service state.
- `state: reloaded` appears only in a handler.
- The handler is notified only when the **virtual host** changes.

This combines **idempotence + notification** cleanly for services supporting configuration reload. Do not blindly swap reload for restart; consult service documentation and test actual behavior.

## 10. Prepare Connectivity to the Lab Host

Before running the playbook, verify the controller sees the right VMs and has management permissions.

Check host targeting:

```bash
cd ansible-web-lab

ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts
```

`web-lab-01` and `web-lab-02` must map to real addresses you manage. Do not use the documentation IPs above and then mistake `UNREACHABLE` for a playbook bug.

Verify SSH connectivity and Python:

```bash
ansible -i inventories/staging/hosts.yml \
  web -m ansible.builtin.ping --limit web-lab-01
```

`ansible.builtin.ping` is not ICMP ping; it tests Ansible connectivity and Python module execution on the host. A `pong` result indicates healthy connectivity, **not yet that sudo works or apt repositories are reachable**.

If sudo requires a password, add the interactive prompt option on real runs:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml \
  --limit web-lab-01 \
  --ask-become-pass
```

This is a **real execution** command; run it only after checking hosts, files, and permissions. Never put plaintext `ansible_become_password` in Git. In CI/AWX, retrieve secrets from a credential store or Ansible Vault according to policy.

## 11. Check Before Modifying the VM

With all sample files in the repository, run:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --check --diff
```

**Interpret these checks properly:**

| Tool | What It Verifies | What It Does Not Guarantee |
| --- | --- | --- |
| `--syntax-check` | Playbook structure and basic parsing | Whether modules will run or Nginx installs cleanly |
| `--list-hosts` | Selected host scope | Connectivity, sudo, or app readiness |
| `--check` | Predicts changes for modules supporting check mode | Does not guarantee every task executes identically to a real run |
| `--diff` | Displays file/attribute differences where supported | Does not confirm health and may expose secrets |

**Special caveat on a fresh machine:** if Nginx is not yet installed, `--check` may predict installing the package **without actually creating `/etc/nginx/conf.d`**. Template tasks depending on that uncreated directory may fail or skip, and `uri` in check mode cannot prove Nginx is serving. Therefore, dry-run output on a brand-new host is only indicative. Perform a real run on an authorized lab VM, verify the state, and then use check/diff when preparing subsequent changes.

In this lab containing no secrets, `--diff` helps visualize template changes. When managing config files containing tokens or certificates, **never store diffs containing plaintext secrets**; use `no_log` and proper artifact policies.

## 12. First Real Run on One Host (Canary)

Only after replacing inventory addresses with real lab hosts and verifying SSH host keys and sudo rights:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

If sudo requires a prompt, add `--ask-become-pass`. If using a specific SSH key, pass `--private-key /path/to/key` or use an approved SSH agent/Machine Credential. Never pass private key contents on the command line.

**Expected flow on the first run against a clean VM:**

1. Gather facts for the host.
2. Assert Debian family and valid parameters.
3. Install Nginx (`apt` task may report `changed`).
4. Create document root (`changed` if absent).
5. Create `index.html` (`changed` if absent).
6. Create `ansible-demo.conf` (`changed` if absent), triggering `notify`.
7. Enable and start the Nginx service if needed.
8. Flush handlers: validate syntax then reload.
9. Loopback HTTP GET succeeds and content assertion passes.

Illustrative recap output:

```text
PLAY RECAP **************************************************************
web-lab-01 : ok=... changed=... unreachable=0 failed=0 skipped=...
```

Do not expect fixed `ok`/`changed` counts on the first run: depending on whether Nginx, apt cache, files, or the service already existed, `changed` counts will vary. Inspect task details and verify actual target state.

## 13. Verify Nginx and Rendered Output on the Target Machine

### 13.1. Verify via Ansible

The playbook already includes `uri` and `assert`, and you can also run an independent read check on the staging host:

```bash
ansible -i inventories/staging/hosts.yml \
  web -m ansible.builtin.command \
  -a "systemctl is-active nginx" \
  --limit web-lab-01 --become
```

This command only reads status; because it uses `command`, the ad-hoc output may report `changed` by default even though it altered nothing. Do not use `changed` counts from this verification command to judge the main playbook's idempotence.

To inspect HTTP status and content directly on the VM, SSH to the verified host and run:

```bash
curl -fsS http://127.0.0.1:8081/
```

The HTML output should contain:

```html
<h1>Ansible Web Lab</h1>
<p>Web server configured automatically by Ansible.</p>
<p>Environment: staging</p>
```

This is an **illustrative expected excerpt**, not output captured from a live VM during this writing.

### 13.2. Why Might `IP:8081` Fail from the Controller?

The playbook binds Nginx to `127.0.0.1` **on each VM**, not on an external network interface. Thus `http://192.0.2.31:8081/` from the controller is expected not to work even when the playbook succeeds. This is a safe lab design, **not a handler failure**.

To view the page in a browser on your workstation after verifying the host and authorized SSH access, set up a tunnel:

```bash
ssh -L 18081:127.0.0.1:8081 automation@LAB_HOST_NAME
```

In another terminal on your **workstation**:

```bash
curl -fsS http://127.0.0.1:18081/
```

`LAB_HOST_NAME` must be the real DNS/IP of an authorized VM; do not use the placeholder string literally. Port forwarding tunnels connections through SSH without opening port 8081 on a public interface.

## 14. Second Run to Verify Idempotence

Keep everything unchanged:

- Git commit/playbook/templates and `group_vars` file.
- Inventory, selected host, and permissions.
- Package repositories and service state outside Ansible control.
- No external tool editing `/etc/nginx/conf.d/ansible-demo.conf` or `index.html` between runs.

Re-run the exact same command:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

Once the host has converged:

- Directory and files match expected content/mode, so `file`/`template` tasks report `ok`.
- Virtual host is unchanged → **no notification sent**, neither handler runs.
- Service is running and enabled → `systemd_service: state=started` needs no restart.
- HTTP GET continues returning 200.
- Recap normally shows `changed=0`, `failed=0`, `unreachable=0`.

Note: APT metadata refreshes governed by `cache_valid_time`, package repo updates, or drift on the host can yield different changed counts. Whenever `changed > 0` appears, inspect which task changed instead of blindly assuming the playbook is broken.

**This means two real runs on the same host with identical config**, not comparing run 1 on `web-lab-01` against run 2 on `web-lab-02`. If an external tool modified a file, Ansible restoring the desired state and reporting `changed` is valid; run one more time after convergence.

## 15. Experiment A — Change Only HTML Content

Edit **only** `inventories/staging/group_vars/web.yml`:

```yaml
nginx_site_title: "Ansible Web Lab - v2"
```

Keep port, listen address, and document root unchanged. Run the playbook on `web-lab-01`.

Expectations:

| Task | Result When Title Changes | Reason |
| --- | --- | --- |
| `Render HTML page from template` | `changed` | HTML content differs |
| `Render Nginx virtual host from template` | `ok` | Nginx template does not reference title |
| `Validate Nginx configuration syntax` handler | Skipped / did not run | No new notification |
| `Reload Nginx...` handler | Skipped / did not run | Virtual host file unchanged |
| HTTP GET and assert | Passed | Updated page contains new title |

Key takeaway: **Not every file change requires restarting/reloading a service**. If the HTML template task also had `notify: nginx_config_changed`, handlers would fire unnecessarily. Attach notifications only to resources that require the service to reload.

Run one more pass without changes to confirm the HTML task returns to `ok`.

## 16. Experiment B — Change Nginx Port to Trigger Handlers

After testing the title change, update the staging port variable from `8081` to `8082`:

```yaml
nginx_listen_port: 8082
```

**Only use a lab port confirmed free of other services.** The playbook restricts ports to 1024–65535 and loopback; this is a basic guardrail, not a substitute for checking actual port conflicts.

Run:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --diff
```

Expectations:

- Virtual host re-renders from `listen 127.0.0.1:8081` to `listen 127.0.0.1:8082`.
- Template task reports `changed` and notifies `nginx_config_changed`.
- `flush_handlers` runs `nginx -t` validation first, then reloads.
- HTTP health check automatically uses port `8082` from the variable instead of `8081`.
- Once converged, running again triggers no handlers.

If Nginx fails to reload or health fails, **do not force `changed_when: true` just to trigger handlers**. Inspect the validation error, service status, port conflict, config file, and host state.

After testing, you can revert `nginx_listen_port: 8081` and re-run the playbook to restore the original port. Returning to the old port is also a **valid change**, so the handlers must run once.

## 17. Why Do Handlers Sometimes Not Run?

Before editing the playbook, check in order:

1. **Did the source task run?** Was it skipped by `when`, `tags`, or `--limit`?
2. **Did the source task report `changed`?** Did the template actually produce new content or attributes?
3. **Does the task have `notify`?** Only the virtual host template notifies in this lab.
4. **Do `notify` and `listen` names match?** `nginx_config_changed` must match identically.
5. **Was the handler loaded?** In this lab it sits under `handlers` of the same play.
6. **Has a flush point been reached?** `meta: flush_handlers` runs pending handlers before HTTP GET.
7. **Did an error happen before flushing?** If a host failed/became unreachable, handlers may not execute.
8. **Did a handler fail?** If `nginx -t` returns nonzero, fix the configuration before reloading.
9. **Are you running with `--check`?** Check mode predicts changes and skips command tasks; do not treat it as evidence of real handler behavior.

If the Nginx template task reports `ok` on the second run, handlers **not running** is the desired outcome, not a bug.

### Does Notifying Multiple Times Restart Multiple Times?

Suppose a role later creates three virtual host files, each notifying the same topic. Within a single flush cycle on a host, handlers are generally **deduplicated and run once**, even if multiple tasks changed. If another notification happens after a `flush_handlers` call, the handler can be queued for the next flush cycle.

This avoids redundant reloads in the same phase, though it **does not replace proper ordering design**. Place flushes at logical milestones, especially before health checks.

## 18. Layered Troubleshooting

| Symptom | Possible Cause | Check Step |
| --- | --- | --- |
| `UNREACHABLE` | Placeholder IP not replaced, wrong DNS/SSH key/port, or firewall | Inventory, routing, host key, Machine Credential |
| `Missing sudo password` | SSH account lacks valid `become` setup | `--ask-become-pass`, sudoers, or credential store |
| `ansible_facts['os_family']` mismatch | Executed against non-Debian/Ubuntu host | Verify OS; adapt playbook/modules for distro |
| `apt` fails | Package repo, permissions, cache, or lock | APT error message, sudo rights, mirror, and lock |
| `template` cannot find file | Wrong `src` or `templates/` placed in wrong folder | Check project tree and search paths |
| `nginx -t` reports error | Config syntax, port/listen, include, or other broken file | Read stderr and referenced Nginx files |
| Handler doesn't run when title changes | Only HTML changed, not virtual host | Intended design of this lab |
| Handler runs on every pass | Non-deterministic template or external tool editing file | Safe `--diff`, audit variables and non-Ansible changes |
| Nginx restarts on every run | `state: restarted` used in main tasks | Switch to `started` + `reloaded` handler |
| HTTP 404 | Wrong root, missing index, unmatched server block | HTML file, nginx conf includes, request path |
| HTTP connection fails | Nginx not started/reloaded, port conflict, or wrong URL | `systemctl status`, `nginx -t`, `ss -ltn` |
| HTTP 200 with wrong content | Template/vars mismatch or another virtual host matched | Inspect response, `group_vars`, and active config |
| Controller cannot reach port 8081 | Nginx binds VM loopback | Use SSH tunnel; do not open public ports casually |
| `--check` on clean VM fails template | Package and directories not created yet | Bootstrap with real run in lab before using check mode |
| Only one host in group differs | Different hostvars, package version, Nginx config/drift | Inspect per-host recap; narrow with `--limit` |

### Post-Handler-Failure Remediation

If the `ansible-demo.conf` template task succeeded but the `nginx -t` handler failed, the new configuration file may **already exist on disk** while the service has not reloaded. A subsequent Nginx start/restart could fail while that invalid file remains. Remediation workflow:

1. Identify the exact file and line Nginx flagged.
2. Fix the template/variables in Ansible source rather than hotfixing production so Git diverges from live state.
3. Re-run syntax/diff checks within appropriate scope.
4. Apply on a lab host so handlers validate and reload.
5. Verify health and impact before expanding rollout.

This is why production combines **pre-deployment checks, validation, and recovery plans**. Handler validation reduces the risk of loading invalid config, but it is not an atomic file transaction rollback.

## 19. Security, Vault, and Least Privilege in the Web Server Lab

This example serves only static HTML and holds no secrets. Still, real-world applications introduce additional concerns:

- **SSH keys:** store only on a secured controller/runner/credential store; verify SSH host keys.
- **Become:** the `automation` account needs sudo only for package installation, writing `/etc`, and systemd. To tighten further, separate unprivileged tasks from plays using `become: true`.
- **File ownership:** `root:root` for Nginx config; HTML has mode `0644` because the content is public.
- **Listening address:** the lab binds only `127.0.0.1`; exposing externally requires firewall, ACL, TLS, auth, and logging controls.
- **Secrets:** passwords/keys for HTTPS, upstreams, or APIs must never be stored in plaintext in `group_vars` or Git. Use Ansible Vault or a secret manager with environment-scoped access.
- **Diff/logs:** `--diff` can print plaintext template contents; if a template contains secrets, set `no_log: true` and do not retain diff output in CI artifacts.
- **Supply chain:** pin Ansible Core/collection versions and base images/VMs per policy, and record commits and job outcomes for auditing.

Illustrative task for a **sensitive file** if deploying HTTPS later:

```yaml
- name: Place sensitive configuration file only when genuinely required
  ansible.builtin.template:
    src: private-config.j2
    dest: /etc/demo-api/private.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

This snippet **is not part of the main Nginx lab playbook**, as there is no `private-config.j2` and no credentials are needed for a static page. In real usage, also safeguard temp files, backups, process memory, and app permissions; Vault only encrypts secrets at rest and does not protect plaintext rendered on disk.

## 20. Organizing the Playbook into a Role When Scaling

When multiple playbooks configure Nginx or multiple groups reuse it, extract the logic into a role.

Reference structure:

```text
roles/
└── nginx_web/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
        ├── nginx-site.conf.j2
        └── index.html.j2
```

When structured as a role:

- Defaults like port and site title can live in `roles/nginx_web/defaults/main.yml`.
- Staging/production differences stay in inventory `group_vars`.
- Tasks and handlers move into `tasks/main.yml` and `handlers/main.yml`.
- Templates move under `roles/nginx_web/templates/`, referenced by filename in `src`.
- Playbooks invoke the role via `roles:` or `include_role` as designed.
- Role testing can use Molecule or a test VM with a two-pass run and health checks.

Example playbook after refactoring:

```yaml
---
- name: Configure Nginx via shared role
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  roles:
    - role: nginx_web
```

This is an **extension path**, not an extra file required for the basic lab. When migrating logic, preserve flush/health-check points: if `flush_handlers` previously sat in tasks, ensure handlers are defined, notified, and post-checks run after configuration is applied.

If packaging the role into an internal collection, use FQCNs and version management so CI/AWX/Controller runs the exact tested version. Whether using a role or a direct playbook, the core goal remains **declarative state, conditional handlers, and real post-verification**.

## 21. Multi-Host Rollout and CI/CD Workflow

A controlled deployment pipeline:

```mermaid
flowchart TD
    A["Commit/PR changing template"] --> B["Review + syntax/lint"]
    B --> C["Inventory and --list-hosts"]
    C --> D["--check --diff on prepared staging"]
    D --> E["Real run on one canary host"]
    E --> F["Flush handler + HTTP health"]
    F --> G{"Health passes?"}
    G -- "No" --> H["Stop rollout, investigate, and recover"]
    G -- "Yes" --> I["Run remaining staging hosts"]
    I --> J["Re-run, inspect changed"]
    J --> K["Approve production rollout"]
```

For multiple hosts:

- Keep `serial: 1` or an appropriate batch size to limit blast radius.
- Use `--limit` for canary, remembering `serial: 1` does not handle load balancer draining/undraining by itself.
- Separate **source code** from **environment data**. One template can serve many hosts via different group vars, without mixing staging and production secrets.
- Record commit, Ansible Core/collection versions, inventory/limit, changed tasks, executed handlers, and health results.
- If a job fails, CI must report true failure; never use `|| true` to mask deploy failures.
- Protect logs and artifacts if internal variables or sensitive data may appear.

CI automation can run syntax checks and check mode against prepared staging VMs, but **must not auto-apply to production from untrusted pull requests**. SSH and Vault access must be granted only to approved runners/jobs with least-privilege scope.

## 22. Advanced Exercises

### Exercise 1 — Standardize One Host

Create all six files matching the lesson layout and replace the illustrative host with a Debian/Ubuntu lab VM. Run `--list-hosts`, `--syntax-check`, and `ansible.builtin.ping`. Once authorized, perform a real run and confirm HTTP 200.

**Deliverables:** project directory tree, recap output, and a non-sensitive snippet of the HTTP response.

### Exercise 2 — Prove Handlers Do Not Run on Second Pass

Run the playbook twice with identical inputs. Note which tasks report `changed` on the first run and `ok` on the second, demonstrating that Nginx does not reload when the virtual host is unchanged.

**Explain:** why `service: started` in main tasks differs from `service: reloaded` in handlers.

### Exercise 3 — HTML Content vs Reload

Change `nginx_site_title` while keeping the port identical. Re-run. Use task output to confirm HTML reported `changed`, virtual host reported `ok`, and handlers did not run.

**Explain:** why not every changed file should notify the same handler.

### Exercise 4 — Port Variable and Validation

Change `nginx_listen_port` to 8082. Inspect the virtual host diff, observe validation/reload, and check health on the new port. Re-run to confirm converged state.

**Explain:** the purpose of the `listen` topic and why validation precedes reload.

### Exercise 5 — Controlled Syntax Error

On a lab VM only, deliberately introduce a small syntax mistake in the virtual host template and run the playbook. Observe the `nginx -t` handler rejecting it and determine the effect on the rendered file on disk. Then fix the template in Git/source and re-run.

**Note:** do not test in production and never intentionally restart live user-facing Nginx. Document why handler validation does not roll back the file on disk.

### Exercise 6 — Multiple Hosts and `serial`

Use two staging VMs. Run canary `--limit web-lab-01`, then roll out the whole `web` group with `serial: 1`. Inspect the per-host recap and prove a notification on one host does not force the other host to reload.

### Exercise 7 — Validate Invalid Variables

Try setting `nginx_listen_port: 80` or `nginx_listen_address: 0.0.0.0`. Verify the `assert` task halts the play per lab safety guardrails. Explain why changing network exposure policies requires separate review.

### Exercise 8 — Refactor Logic into a Role

Move tasks, handlers, and templates into `roles/nginx_web`, separating defaults from group vars. Write a short playbook invoking the role while preserving idempotence, validation, and health checks.

### Exercise 9 — Author a CI Test Checklist

Design a pipeline with syntax-check, inventory scope, safe check/diff, canary, health, a second run testing idempotence, and version evidence capture. Classify which steps are read-only and which can modify hosts.

### Exercise 10 — Simulate Drift

On a lab VM after convergence, manually make a valid edit to `ansible-demo.conf` or change owner/mode of an Ansible-managed file. Re-run the playbook and determine whether reporting `changed` is an idempotence bug. Run another pass to confirm drift is gone.

**Do not** induce drift on production hosts or files shared with other applications.

## 23. Self-Assessment Questions

1. Why put port and site title variables in `group_vars` instead of hardcoding them in the playbook?
2. In this example, what does `ansible.builtin.template` do differently from `ansible.builtin.copy`?
3. Where is `{{ nginx_listen_port }}` evaluated, and where is `$uri` evaluated?
4. Why doesn't the HTML template task need to notify the Nginx reload handler?
5. Does a task with `notify` that reports `changed: false` trigger its handler?
6. Why do two handlers share `listen: nginx_config_changed`?
7. Why must `meta: flush_handlers` run before the `uri` task in this playbook?
8. If `nginx -t` fails, is the template file on disk rolled back automatically?
9. How do `state: started` and `state: restarted` differ on re-runs?
10. Why can `uri` on the managed host verify the page even though the lab binds Nginx to `127.0.0.1`?
11. When can `--check --diff` produce incomplete results on a machine without Nginx installed?
12. Does `changed=1` on a second run always prove a playbook is non-idempotent? What should you inspect?
13. What risk does `serial: 1` mitigate, and which risks does it leave unaddressed?
14. Why verify SSH host keys and avoid embedding sudo passwords in inventory?
15. When exposing Nginx outside the VM, what additional protective layers are required?
16. To reuse this logic across staging and production, how should inventory, roles, and secrets be organized?

## 24. Final Acceptance Checklist

Before marking the lab complete, verify:

- [ ] Inventory contains the right `web` group; `--list-hosts` selects no unintended hosts.
- [ ] Controller has valid SSH keys, host-key trust, and sudo privileges.
- [ ] `group_vars/web.yml` defines port, bind address, document root, site title, and environment.
- [ ] `assert` task halts execution outside Debian/Ubuntu or with unsafe variables.
- [ ] Nginx is installed and `systemd_service` ensures it is `started`/`enabled`.
- [ ] `index.html` renders from Jinja2 with accurate data and proper owner/mode.
- [ ] Virtual host renders to `/etc/nginx/conf.d/ansible-demo.conf`.
- [ ] Virtual host task has `notify`; HTML task does not notify reload.
- [ ] Validation handler runs `nginx -t` before reload and does not falsely report changed.
- [ ] `meta: flush_handlers` runs before HTTP GET and content checks.
- [ ] First run succeeds with HTTP 200 on each VM's loopback.
- [ ] Second run with identical input produces no redundant changes.
- [ ] Changing title changes only HTML; changing port triggers handler validation and reload.
- [ ] Check/diff, logs, and artifacts contain no SSH keys, passwords, or tokens.
- [ ] An investigation plan exists for validation, service, or health failures.

## Key Takeaways

- **Playbooks describe desired state**: Nginx package present, document root exists, config/HTML files rendered, and service running.
- **Jinja2 templates** separate configuration logic from environment data; the same playbook serves multiple hosts via inventory and `group_vars`.
- **`notify` triggers handlers only when the task reports `changed`**. Notify only on files/changes that actually require a reload or restart.
- **Validating handlers before reloading** reduces the risk of loading broken Nginx configurations; `flush_handlers` ensures health checks run after changes take effect.
- **Re-running with identical inputs** is a key idempotence test, though any persistent `changed` warrants checking for drift or package/repo shifts.
- **Safety before speed**: scope hosts with `--limit`, use syntax checks and check/diff mindfully, roll out to a canary first, and verify live HTTP before expanding.
- **The lab binds loopback**, avoiding accidental public exposure or production credentials; moving to live services adds TLS, firewalls, auth, monitoring, secrets management, and rollback plans.
