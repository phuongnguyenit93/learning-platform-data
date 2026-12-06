# Organizing Inventory, Playbooks, Roles, and Collections Directories in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the functions of **inventory**, **playbook**, **role**, and **collection** in an Ansible project.
- Propose a controllable directory structure for multiple environments such as `dev`, `staging`, and `production`.
- Organize `group_vars`, `host_vars`, `defaults`, `tasks`, `handlers`, `templates`, and configuration files according to clear boundaries of responsibility.
- Create a sample project deploying Nginx with environment-specific settings while sharing a common role.
- Inspect inventories, limit target hosts, preview changes, and manage collection dependencies in team workflows or CI/CD.

## 1. Why Does Directory Layout Affect Operations?

A DevOps team might start with a single `hosts.ini` file and one `site.yml` playbook. As host counts grow, the same change must apply across multiple environments, server roles, and application versions. If everything is mixed into a single playbook, seemingly simple questions become hard to answer: where are production hosts listed, which variables belong to an environment, where is Nginx configuration logic, which collection modules does a role depend on, or who modified a sensitive value?

**Directory organization expresses the system's boundaries of responsibility.** For learning infrastructure configuration automation with Ansible, a good structure helps teams manage multiple hosts consistently, share logic, and verify changes before execution.

For example, suppose a team manages two environments:

| Component | `dev` | `production` |
| --- | --- | --- |
| Web hosts | `web-dev-01` | `web-prod-01`, `web-prod-02` |
| Test website HTTP port | `8080` | `80` |
| Display name | "Website DEV" | "Website Production" |
| How Nginx is installed, configured, and managed as a service | Same | Same |

Here, the **inventory and variables** describe the machines and per-environment differences; the **role** holds the Nginx configuration logic; and the **playbook** decides which host group runs that role. If using modules/plugins outside Ansible's core, **collections** manage their distribution source and versions.

## 2. Four Core Concepts and Their Relationships

| Component | Question Answered | Typical Location |
| --- | --- | --- |
| **Inventory** | *Which hosts to run on, and how are they grouped?* | `inventories/<environment>/hosts.yml` |
| **Playbook** | *Which tasks or roles to run, and in what order?* | `playbooks/*.yml` |
| **Role** | *How is a specific configuration responsibility implemented?* | `roles/<role-name>/` |
| **Collection** | *Who packages and distributes modules, plugins, and roles, and at what version?* | Installed via Ansible Galaxy or `ansible_collections/<namespace>/<name>/` |

Do not confuse a **role** with a **collection**. A role is a reusable unit of functionality, such as `nginx_web`. A collection is a namespaced distribution unit that can contain multiple roles, modules, plugins, and documentation. A role can live in a project's `roles/` directory or inside a collection.

```mermaid
flowchart TD
    A["Playbook: site.yml"] --> B["Inventory: dev or production"]
    A --> C["Role: nginx_web"]
    B --> D["Selected hosts and environment variables"]
    C --> E["Tasks / handlers / templates / defaults"]
    E --> F["ansible.builtin or external collection modules"]
    D --> G["Execute tasks on managed nodes"]
    F --> G
```

The practical flow is: an operator or pipeline selects an **inventory** with `-i`, Ansible reads the **playbook**, applies variables, and invokes **roles/tasks** on the selected hosts. Tasks call the appropriate **modules**. Good organization keeps all four elements clear before running a command.

## 3. Recommended Directory Structure

For a standalone Ansible project with multiple environments and internal roles, you can start like this:

```text
ansible-project/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   ├── all.yml
│   │   │   └── web.yml
│   │   └── host_vars/
│   │       └── web-dev-01.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           ├── all.yml
│           └── web.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── nginx_web/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            ├── default-site.conf.j2
            └── index.html.j2
```

This is **a project convention**, not the only layout Ansible accepts. Whatever layout you choose, the team must stay consistent on inventory locations, naming, variable sources, and role/collection search paths.

Purpose of each directory:

- `inventories/`: separates host lists and variables by environment. Passing the right path with `-i` reduces accidental targeting.
- `group_vars/`: variables applied to inventory groups, such as `web`. `all.yml` targets the special `all` group, applying to every host in that inventory.
- `host_vars/`: per-host variables, used only when a host genuinely differs from peers in its group.
- `playbooks/`: entry points for workflows such as configuring web servers, databases, or renewing certificates.
- `roles/`: reusable logic decoupled from host lists and environments.
- `requirements.yml`: declares **external dependencies** like collections/roles so developer machines and CI install the same dependency versions.
- `ansible.cfg`: project-wide settings, such as role search paths.

Notably, this example **does not set production inventory as the default** in `ansible.cfg`. Operators always pass `-i` explicitly so the target environment is visible right in the command. This is a helpful operational choice, not a mandatory technical restriction of Ansible.

## 4. Inventory: Separating Target Hosts and Environment Variables

### 4.1. Each Environment Has Its Own Inventory

`inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
```

`inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 198.51.100.31
          ansible_user: deploy
        web-prod-02:
          ansible_host: 198.51.100.32
          ansible_user: deploy
```

These IP addresses belong to documentation-reserved ranges; when practicing, replace them with IPs or DNS names of test machines you are authorized to manage. `web-dev-01` is the inventory hostname, while `ansible_host` is the actual connection address. `ansible_user` sets the SSH login user. If not pre-authorized, that account needs authentication and privilege escalation configured appropriately for the tasks.

Both inventories define a `web` group. Consequently, the same playbook targeting `hosts: web` works across both environments; differences depend on the inventory chosen at runtime.

### 4.2. Group Variables Describe Environment Differences

`inventories/dev/group_vars/all.yml`:

```yaml
---
deployment_environment: dev
```

`inventories/dev/group_vars/web.yml`:

```yaml
---
nginx_web_port: 8080
nginx_web_page_title: "Website DEV"
```

`inventories/production/group_vars/all.yml`:

```yaml
---
deployment_environment: production
```

`inventories/production/group_vars/web.yml`:

```yaml
---
nginx_web_port: 80
nginx_web_page_title: "Website Production"
```

`inventories/dev/host_vars/web-dev-01.yml` (illustrating a per-host exception):

```yaml
---
nginx_web_page_title: "Website DEV - test host 01"
```

Ansible automatically loads matching `group_vars`/`host_vars` when placed next to the inventory source as shown. The filename `web.yml` matches the `web` group; `web-dev-01.yml` matches the host name. If `nginx_web_page_title` is set in **role defaults**, `group_vars/web.yml`, and `host_vars/web-dev-01.yml`, the value in `host_vars` is used for that host in this scenario. However, Ansible has **many other variable precedence levels** such as play vars and extra vars; do not assume `host_vars` always beats every variable source.

**Rule for choosing variable levels:** use `group_vars` for group-wide conventions, `host_vars` for justified exceptions, and role `defaults` for overridable default values. The fewer per-host exceptions you have, the easier it is to spot configuration drift.

### 4.3. Verify the Host List Before Running

From the `ansible-project/` root directory:

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

`--graph` lets you inspect group and host hierarchy. To inspect variables for a specific host, use `ansible-inventory -i inventories/dev/hosts.yml --host web-dev-01`; be careful when saving or sharing output since inventory variables can contain sensitive data.

## 5. Playbook: Entry Point Expressing Deployment Intent

`playbooks/site.yml`:

```yaml
---
- name: Configure web servers with a shared role
  hosts: web
  become: true
  roles:
    - nginx_web
```

This playbook contains no IP list, hardcoded web ports, or environment names. It simply selects the `web` group, requests privilege escalation for system tasks, and invokes the `nginx_web` role. The role search path is configured in the next section.

If you later add a `database` group, a separate playbook can target `hosts: database` and call a `postgresql` role. More complex operations can be split into `site.yml`, `deploy.yml`, `maintenance.yml`, or multiple playbooks by responsibility. Filenames are project conventions and hold no special meaning to Ansible unless referenced on the command line or via imports.

## 6. Role: Packaging Nginx Configuration Logic

A role automatically loads standard files such as `tasks/main.yml`, `defaults/main.yml`, and `handlers/main.yml` when present. This separates **execution logic**, **default values**, and **reactions to configuration changes**.

### 6.1. Default Values

`roles/nginx_web/defaults/main.yml`:

```yaml
---
nginx_web_port: 80
nginx_web_page_title: "Website managed by Ansible"
```

Values in role defaults have low precedence; inventories can override them without copying or modifying role task code. The `nginx_web_` prefix avoids variable name collisions when a project uses multiple roles.

### 6.2. Role Tasks

`roles/nginx_web/tasks/main.yml`:

```yaml
---
- name: Ensure Nginx package is installed
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Manage Nginx site configuration
  ansible.builtin.template:
    src: default-site.conf.j2
    dest: /etc/nginx/sites-available/default
    owner: root
    group: root
    mode: "0644"
  notify: Reload nginx

- name: Create HTML page from inventory variables
  ansible.builtin.template:
    src: index.html.j2
    dest: /var/www/html/index.html
    owner: root
    group: root
    mode: "0644"

- name: Ensure Nginx service is enabled and running
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

The `ansible.builtin.apt` module in this example targets Ubuntu/Debian. For other operating systems, adjust the module or split tasks by OS family. `ansible.builtin.template` reads files from the role's `templates/` directory and renders Jinja2 expressions, which fits when ports or content must vary by environment.

### 6.3. Shared Templates with Variable Values

`roles/nginx_web/templates/default-site.conf.j2`:

```nginx
server {
    listen {{ nginx_web_port }};
    server_name _;
    root /var/www/html;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

`roles/nginx_web/templates/index.html.j2`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ nginx_web_page_title }}</title>
</head>
<body>
  <h1>{{ nginx_web_page_title }}</h1>
  <p>Environment: {{ deployment_environment }}</p>
  <p>Ansible host: {{ inventory_hostname }}</p>
</body>
</html>
```

When run with `-i inventories/dev/hosts.yml`, Ansible reads port `8080` from `group_vars/web.yml`, `deployment_environment` from `group_vars/all.yml`, and the special title for `web-dev-01` from `host_vars`. When selecting the production inventory, the templates use port `80` and the production title. **The exact same role** works without branching on environment names inside tasks.

This example overwrites Nginx's default site configuration and default HTML page. Run it only on dedicated lab machines; if a machine already serves another website, design dedicated site files, ports, and paths before applying.

### 6.4. Handlers Only Run When Notified of Changes

`roles/nginx_web/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

The task managing `default-site.conf.j2` has `notify: Reload nginx`. When the actual configuration content changes and the task reports `changed`, the handler is triggered; Ansible normally runs handlers after a play's tasks, and each notified handler runs once in that handler phase. Updating the HTML page does not require reloading Nginx, so that task does not notify the handler.

In real operations, add configuration validation for Nginx before reloading. For larger projects, roles can also include `files/` for verbatim file copies, `meta/` for metadata/dependencies, `vars/` for high-precedence internal role variables, and `tests/` for role testing. You do not need to create every directory at initialization.

## 7. Configuring Role and Collection Paths

`ansible.cfg` at the project root:

```ini
[defaults]
roles_path = ./roles
```

In this layout, the playbook sits in `playbooks/`, while roles sit in `roles/` alongside it. Setting `roles_path` helps Ansible locate roles when executed from the project. Ansible follows its own configuration lookup order influenced by environment variables, working directory, and user configuration; in CI, verify which configuration is actually loaded and pin the working directory.

### 7.1. Externally Installed Collections

All modules in the sample role come from `ansible.builtin`, part of core Ansible, so no external collections are required to understand or test the Nginx example. If a project uses modules from `community.general` or a cloud provider collection, declare them in `requirements.yml` so everyone and every pipeline can reproduce the same dependency set.

Example `requirements.yml` for a project **that additionally needs `community.general`**:

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list
```

Version `10.0.0` only illustrates version pinning; when applying in practice, choose a version tested and compatible with your `ansible-core` version. If you also need external roles, `requirements.yml` can have a separate `roles:` section, and you can run `ansible-galaxy role install -r requirements.yml --roles-path roles` to install them. No extra collections are needed for the Nginx example above.

### 7.2. Using FQCNs to Avoid Module Ambiguity

Call modules in playbooks by their **Fully Qualified Collection Name (FQCN)**:

```yaml
- name: Illustrate fully qualified module name
  ansible.builtin.copy:
    src: sample.txt
    dest: /tmp/sample.txt
    mode: "0644"
```

This example only illustrates FQCN syntax; executing the task requires preparing an appropriate `sample.txt`. `ansible.builtin.copy` explicitly identifies which collection owns the module. For external modules, the FQCN takes the form `<namespace>.<collection>.<module>`. Being explicit avoids module name collisions across collections and makes reviews clearer.

### 7.3. Developing Internal Collections

When multiple projects share internal modules, plugins, or roles, you can package them into an organization-namespaced collection. A common layout looks like:

```text
collections/
└── ansible_collections/
    └── acme/
        └── infrastructure/
            ├── galaxy.yml
            ├── roles/
            │   └── nginx_web/
            ├── plugins/
            │   └── modules/
            └── README.md
```

`acme` and `infrastructure` are placeholder names. The role can then be referenced by its full name `acme.infrastructure.nginx_web`, provided the collection sits in an Ansible-recognized search path or is properly installed. This is a **scaling option** when separate distribution, versioning, and cross-repository reuse are needed; smaller projects can keep internal roles in `roles/` for simpler development.

Do not force all logic into a collection just because you use Ansible. Collections add build, test, release, and compatibility overhead; extract one only when distribution and reuse benefits are clear.

## 8. Testing Workflow per Environment

From the `ansible-project/` root, with Ansible installed on the control node, SSH reachability to targets, and an account with `sudo` privileges:

```bash
# 1. Verify inventory and host groups
ansible-inventory -i inventories/dev/hosts.yml --graph

# 2. Check the exact hosts the playbook will affect
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --list-hosts

# 3. Check playbook syntax
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --syntax-check

# 4. Preview changes; accuracy depends on module support
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml --check --diff

# 5. Run for real in dev
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml

# 6. Run again to verify whether tasks still report changed
ansible-playbook -i inventories/dev/hosts.yml playbooks/site.yml
```

Once configuration is applied and conditions remain unchanged, desired-state tasks normally report `ok` on subsequent runs. This is **idempotency**, making repeated playbook runs safer in most cases. Even so, package installation, privilege escalation, networking, or service reloads can still fail; inspect actual output rather than relying purely on assumptions.

After verifying on a test host, you can access the demo page at `http://<dev-host-ip>:8080/` if network and firewall rules permit. For production, the sample port is `80`, and you must confirm the host is genuinely dedicated to this role.

Before deploying to production, verify the **right inventory**, **right host count**, **right dependency versions**, and **right change content**. You can roll out one machine at a time with `--limit`:

```bash
# Target a single production host as an initial check
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit web-prod-01 \
  --check --diff
```

After this preview, an actual run on the selected host must still follow your organization's approval process. `--check` only simulates changes that modules support; it does not guarantee all runtime or dependency errors will surface beforehand. Combine CI/CD, peer review, Ansible Lint, staging tests, group/host limiting, and post-deployment monitoring.

## 9. Project Governance Rules for Teams

### 9.1. Fix Responsibilities, Avoid Multiple Sources of Truth

- **Inventory** defines hosts and groups; avoid hardcoding IPs directly in roles or playbooks.
- **`group_vars` and `host_vars`** define deployment data; do not duplicate an entire role just to change a port or application name.
- **`defaults`** defines overridable defaults; avoid putting caller-tunable settings in `vars/main.yml` because role `vars` have higher precedence than role `defaults`.
- **Roles** own one clear responsibility, use descriptive task names, and invoke modules via FQCN.
- **`requirements.yml`** pins external project dependencies; version bumps require testing and review.

### 9.2. Protect Sensitive Data

Never place unencrypted SSH private keys, production passwords, or tokens into `group_vars`, `host_vars`, templates, or Git. Use **Ansible Vault** to encrypt sensitive files or values, or integrate a secret manager in larger systems. Keep secrets out of output and consider `no_log: true` on tasks that might emit sensitive values. Vault protects data at rest, while decryption key access, logs, and execution environments must still be secured separately.

### 9.3. Maintain Clear Dev/Production Boundaries

Select inventories explicitly, check `--list-hosts`, restrict scope with `--limit` when needed, and tie pipeline history to configuration commits. If the same host appears in multiple inventories, document clearly why, who owns it, and which variables apply; uncontrolled duplicate definitions make outcomes unpredictable.

### 9.4. Naming and Growth Management

Prefer functional names for directories, groups, and variables such as `web`, `database`, and `nginx_web_port`. Use lowercase and underscores for roles/variables for readability, and follow your team's host naming convention. Split out additional playbooks, roles, or collections only when clear responsibility boundaries or reuse needs exist. In larger projects, add `docs/`, `tests/`, CI check workflows, and runbooks so newcomers do not have to guess defaults.

## 10. Common Errors and How to Spot Them

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Playbook reports role `nginx_web` not found | Role placed in the wrong folder or `roles_path` does not point to the right directory | Verify `ansible.cfg`, working directory, and role paths |
| `hosts: web` matches no hosts | Selected inventory lacks a `web` group or uses another name | Run `ansible-inventory --graph` and `--list-hosts` |
| Variables do not change when switching environments | Wrong `-i` target, group/host names mismatch `group_vars`/`host_vars`, or variable overridden elsewhere | Check the active inventory and where variables are declared |
| Nginx port is right in dev but wrong in production | Value hardcoded in task/template or missing production variable | Move the port into role defaults and each environment's `group_vars/web.yml` |
| Task cannot find a module | Collection not installed, incompatible version, or wrong FQCN | Check `requirements.yml`, `ansible-galaxy collection list`, and module name |
| Re-running always reports `changed` | Task is not idempotent or relies on data that changes every run | Inspect the module, conditionals, and templates rather than only summary output |
| `--check` succeeds but real run fails | Limited module check-mode support, missing privileges/dependencies, or runtime failure caused by the change | Test on a staging host, verify service config, and deploy in batches |

## 11. Practice Exercises

**Exercise 1 — Add a staging environment.** Starting from the sample layout, add `inventories/staging/hosts.yml`, `group_vars/all.yml`, and `group_vars/web.yml`. Configure the `web` group with port `8081`, website title "Website STAGING", and reuse `roles/nginx_web/` and `playbooks/site.yml` unchanged. Write the `--list-hosts` and `--check --diff` commands for staging.

**Exercise 2 — Minimize host exceptions.** Suppose you have 20 web hosts where 18 share the same `nginx_web_page_title` and two use different values. Would you put each value in `defaults`, `group_vars`, or `host_vars`? Explain how that avoids duplication and eases review.

**Exercise 3 — External dependencies.** A new role uses a module from `community.general`. Identify where to declare the dependency, the command to install the collection, and how to call the module with an FQCN. Explain the risk if every teammate installs a different version.

**Exercise 4 — Change control.** A colleague is about to run a playbook against the production inventory. List the commands to verify target hosts, check syntax, preview changes, and limit to a single host; explain the limitations of check mode.

**Self-check hints:** (1) Staging gets its own inventory and variables while keeping the role/playbook intact; pass `-i inventories/staging/hosts.yml` in the commands. (2) Store the shared value in `group_vars/web.yml` and use `host_vars` only for the two exceptions; role defaults hold fallback values. (3) Manage it in `requirements.yml`, install with `ansible-galaxy collection install -r requirements.yml`, call as `namespace.collection.module`, and pin a tested version. (4) Run `ansible-inventory --graph`, `--list-hosts`, `--syntax-check`, `--check --diff`, and `--limit` in sequence; check mode does not replace real testing on staging.

## Summary

In Ansible, **inventories determine target hosts and environment variables**, **playbooks express execution intent**, **roles encapsulate reusable configuration logic**, and **collections package and distribute shared components**. Keeping these boundaries sharp lets you scale from a single test host to many host groups, control differences across environments, and bring changes under repeatable review, verification, and operational workflows. From this foundation, you can dive deeper into Jinja2 variable management, roles, collections, Vault, and designing consistent playbooks for real-world infrastructure.
