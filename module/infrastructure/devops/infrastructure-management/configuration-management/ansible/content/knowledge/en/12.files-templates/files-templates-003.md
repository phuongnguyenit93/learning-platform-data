# Generating Per-Host Configurations with `ansible.builtin.template` and Jinja2

## 1. The Problem: One Configuration Template for Many Hosts

Suppose an operations team manages two web servers, `web01` and `web02`. Both run Nginx and share the same configuration file structure, yet must listen on different ports or domain names. Copying individual configuration variants manually easily introduces drift on later updates: one host is forgotten, one keeps an old parameter, or file permissions end up wrong.

**Ansible templates** solve this by keeping **a single source template** and supplying **a separate set of variables per host**. At execution time, Ansible combines the template with the selected host's variables to generate the final content, then delivers the file to the managed node.

In the Ansible learning module, this technique ties together multiple areas:

- **Inventory, `group_vars`, and `host_vars`:** determining which host receives which configuration values.
- **Connections and privilege escalation:** using SSH/connection plugins, an appropriate account, and `become` when writing to system directories.
- **Playbooks and modules:** deploying files with `ansible.builtin.template`, managing file state, and notifying handlers on change.
- **Jinja2 variables:** value interpolation, conditionals, loops, filters, and required-variable checks.
- **Roles/collections, Vault, pre-change checks:** organizing reusable templates, protecting secrets, using `--check --diff`, and post-verifying across multiple hosts.

> **Principle:** The template describes the shared structure; inventory/vars describe what differs between hosts. Never maintain duplicate configuration files simply because a few parameters differ.

## 2. Distinguishing `template` and `copy`

Two modules commonly used for file management:

| Need | Typically Suitable Choice | Reason |
|---|---|---|
| Push an identical static file to hosts | `ansible.builtin.copy` | No Jinja2 syntax processing needed in the source file |
| Generate configs with per-host hostnames, ports, or domains | `ansible.builtin.template` | Renders content using each host's variables |
| Ensure directory/path, owner, group, and mode | `ansible.builtin.file` | Manages filesystem attributes, not content rendering |
| Change a few lines in an externally managed file | Consider `lineinfile` / `blockinfile` if appropriate | Modifies a controlled portion rather than owning the entire file |

`template` fits when the operations team **owns the output configuration** and wants Ansible to maintain it as a single unit. If another piece of software also modifies the same file, managing the whole file via a template can overwrite changes made by that software. Establish the **source of truth** clearly before choosing a module.

Processing flow:

~~~mermaid
flowchart LR
    A["Inventory<br/>group_vars / host_vars"] --> R["Ansible control node<br/>Jinja2 rendering"]
    B["templates/nginx.conf.j2<br/>shared template"] --> R
    R -->|"SSH / connection plugin"| H1["web01<br/>host-specific nginx.conf"]
    R -->|"SSH / connection plugin"| H2["web02<br/>host-specific nginx.conf"]
    H1 --> V["Configuration validation<br/>and service verification"]
    H2 --> V
~~~

The `src` of `ansible.builtin.template` is normally a path **on the control node** (relative to the playbook or role following Ansible's search rules). `dest` is a path **on the managed node**. Jinja2 is rendered on the control node with the variable context of the host being processed, and the resulting content is managed on the target host.

## 3. Sample Directory Structure

To keep learning clear, use a small Ansible project:

~~~text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── host_vars/
│   ├── web01.example.internal.yml
│   └── web02.example.internal.yml
├── templates/
│   └── nginx.conf.j2
└── deploy-nginx.yml
~~~

The paths and domain names below are examples. When practicing, create the illustrative files in your project and use machines you are authorized to administer. The IP addresses belong to documentation ranges, not real production infrastructure.

Inventory `inventory.ini`:

~~~ini
[web]
web01.example.internal ansible_host=192.0.2.11
web02.example.internal ansible_host=192.0.2.12

[web:vars]
ansible_user=deploy
~~~

`web01.example.internal` and `web02.example.internal` are **inventory hostnames**. The `ansible_host` variable provides the IP/address used to connect. Do not assume they always hold the same value.

### 3.1. Shared Values in `group_vars`

File `group_vars/web.yml`:

~~~yaml
---
web_listen_port: 8080
web_environment: staging
web_server_name: default.example.internal
~~~

This is the shared configuration for the `web` group. The `web_server_name` value is merely an illustrative default; in real deployments, if each host must have an explicitly assigned domain, validate and require explicit declarations rather than allowing an unintended fallback.

### 3.2. Overriding with `host_vars`

File `host_vars/web01.example.internal.yml`:

~~~yaml
---
web_listen_port: 8081
web_server_name: web01.example.internal
~~~

File `host_vars/web02.example.internal.yml`:

~~~yaml
---
web_listen_port: 8082
web_server_name: web02.example.internal
~~~

When Ansible resolves variables for a host, host vars generally override group vars of the same name according to variable precedence rules. Therefore, in this example:

| Variable | `web01.example.internal` | `web02.example.internal` |
|---|---|---|
| `web_listen_port` | `8081` | `8082` |
| `web_server_name` | `web01.example.internal` | `web02.example.internal` |
| `web_environment` | `staging` | `staging` |

`host_vars` files must be placed where Ansible loads them and named to match the **inventory hostname**, not necessarily the `ansible_host` address. If a host belongs to multiple groups with overlapping variable names, or if `--extra-vars` is passed, final values may differ from the example. Check variable sources and overrides used in the command invocation carefully.

## 4. Writing a Jinja2 Template for Nginx Configuration

File `templates/nginx.conf.j2`:

~~~jinja2
# Managed by Ansible. Do not edit this file directly.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    server {
        listen {{ web_listen_port }};
        server_name {{ web_server_name }};

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }
    }
}
~~~

The `{{ variable }}` syntax tells Jinja2 to interpolate the variable's value at that position. Applied to two hosts, the same `.j2` file produces different contents.

Example of the differing section on `web01`:

~~~nginx
server {
    listen 8081;
    server_name web01.example.internal;
    location = /health {
        default_type text/plain;
        return 200 "ok";
    }
}
~~~

On `web02`:

~~~nginx
server {
    listen 8082;
    server_name web02.example.internal;
    location = /health {
        default_type text/plain;
        return 200 "ok";
    }
}
~~~

The two snippets above excerpt only the **`server` block** for illustration; the full rendered file still contains `worker_processes`, `events`, and `http` from the template. The per-host differences come from **variable values**, not from Ansible editing the source template.

### Three Types of Jinja2 Syntax to Recognize

| Syntax | Role | Example |
|---|---|---|
| `{{ ... }}` | Prints a value/expression into file content | `{{ web_listen_port }}` |
| `{% ... %}` | Controls rendering flow | `{% if enable_metrics %}`, `{% for item in items %}` |
| `{# ... #}` | Template-only comment; does not appear in output file | `{# Note for role author #}` |

Unlike `when` in tasks (where expressions are written directly), text templates use `{{ }}` to **output content**. These are two different Jinja2 contexts and their syntax should not be swapped.

## 5. Writing a Safe Template Deployment Playbook

Sample playbook `deploy-nginx.yml`:

~~~yaml
---
- name: Generate per-host Nginx configuration
  hosts: web
  gather_facts: false
  become: true

  pre_tasks:
    - name: Check that required variables are defined
      ansible.builtin.assert:
        that:
          - web_listen_port is defined
          - web_server_name is defined
        fail_msg: "Missing web_listen_port or web_server_name"

    - name: Validate input data types and values
      ansible.builtin.assert:
        that:
          - web_listen_port is integer
          - web_listen_port >= 1024
          - web_listen_port <= 65535
          - web_server_name is string
          - web_server_name is match('^[A-Za-z0-9.-]+$')
        fail_msg: "Invalid port or server_name"

  tasks:
    - name: Install Nginx on authorized Ubuntu or Debian host
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Render and install Nginx configuration
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/sbin/nginx -t -c %s"
      notify: Reload Nginx

    - name: Run pending handlers before verification step
      ansible.builtin.meta: flush_handlers

    - name: Verify HTTP on the managed node itself
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ web_listen_port }}/health"
        status_code: 200
        return_content: true
      register: health_result
      changed_when: false
      become: false
      retries: 5
      delay: 2
      until:
        - health_result.status | default(0) == 200
        - health_result.content | default('') == 'ok'

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

**Explicit assumptions of the example:** Target hosts run Ubuntu/Debian with APT, Nginx is at `/usr/sbin/nginx`, the service system supports `service`, and the SSH account has required `sudo` rights. If the OS, package/service name, or Nginx path differs, adjust accordingly. Target hosts also need an appropriate Python environment for the modules used.

Playbook steps:

1. **Validate inputs:** use `assert` to avoid writing invalid ports or server names into the configuration file.
2. **Ensure package presence:** if Nginx is absent, `apt` installs it. Do not assume every OS uses APT.
3. **Render template:** the `template` module produces content using **each host's** variables.
4. **Validate before replacing file:** `validate` runs the config checker on the temporary file.
5. **Reload only on change:** `notify` triggers the handler when the task result is `changed`.
6. **Verify after reload:** `meta: flush_handlers` executes pending handlers before `uri` checks the HTTP endpoint.

The `web_server_name is match(...)` check is **a simple allowlist** preventing whitespace and control characters in the example. It does not replace full domain validation, certificate issuance, DNS checks, or other business constraints. Values like `web_listen_port` and `web_server_name` should come from reviewed configuration sources.

### Notes on Handlers and Post-Verification

Handlers normally execute at Ansible's handler flush points (usually at the end of the tasks section or end of the play); checking right after a template task without flushing may find the service **has not yet reloaded the new configuration**. Calling `flush_handlers` explicitly prevents verifying against pre-reload state.

The `Reload Nginx` handler fires when the template task reports `changed=true`, such as when file content or metadata changes. If the file already matches the desired state, the task typically reports `ok` and skips unnecessary reloads. Still, that does not prove the service will remain healthy forever: combine with post-deployment application health monitoring.

## 6. Understanding `ansible.builtin.template` Parameters

| Parameter | Role | Notes |
|---|---|---|
| `src` | Template file on the control node | e.g., `templates/nginx.conf.j2` |
| `dest` | Resulting file on the managed node | e.g., `/etc/nginx/nginx.conf` |
| `owner`, `group` | Owner and group of destination file | Requires appropriate privileges to set |
| `mode` | Destination file permissions | Write as a string like `"0644"`; avoid overly broad modes |
| `backup` | Saves a backup of old file on change | May retain sensitive content; needs retention policy |
| `validate` | Command checking temporary file before placing at `dest` | Needs `%s` placeholder; no shell pipelines |
| `force` | Controls overwriting destination file per module rules | Change only when understanding cause and effect |
| `newline_sequence` | Line ending style in rendered output | Useful when target systems require specific CRLF/LF |
| `block_start_string` / `variable_start_string` | Configures Jinja2 delimiters when needed | Change only when template content has delimiter conflicts |

Specifying `mode` as a string is especially important for leading-zero permissions. Writing unquoted `mode: 644` lets YAML parse it as decimal, producing unintended permissions. For secret data such as token-bearing configs, choose a stricter mode (e.g., `"0600"`) and consider ownership, backups, logs, and diff handling.

### Why `validate` Matters

Example:

~~~yaml
validate: "/usr/sbin/nginx -t -c %s"
~~~

With `template`, Ansible writes the newly rendered content to a temporary file and substitutes `%s` with that temporary file path to **run checks before replacing the main file**. If validation fails, the task avoids applying a broken config to the target path.

This checks syntax/semantics supported by the **validation tool**, not an absolute guarantee that the service will reload cleanly or the app will behave properly. If the output file is a **fragment** of a larger config, the validation command must know how to check the fragment in full context. For example, `nginx -t -c %s` suits a **complete Nginx configuration file** as in the example, not naturally a partial file containing only `server { ... }` inside `conf.d`.

`validate` does not run via a shell to interpret pipes/redirects like a normal `shell` command; invoke the executable and arguments directly. For complex validation flows, create a managed validation script and specify that executable after verifying its permissions and content.

### Why Consider `backup`?

`backup: true` preserves an old copy of the replaced file, helpful when investigating changes or rolling back per procedure. However:

- Backups remain on target machines and consume disk space over time.
- If a file holds passwords/tokens, backups can retain **old secrets**.
- Having a file backup does not guarantee safe application or database rollback; related changes require separate plans.

Therefore, `backup` should align with data policies and operational procedures rather than being turned on blindly for sensitive files.

## 7. Using Jinja2 Conditionals and Loops in Templates

Beyond simple interpolation, templates can build content conditionally from variables or lists.

Illustrative `templates/app.conf.j2`:

~~~jinja2
# Managed by Ansible
[application]
name = {{ app_name }}
node = {{ inventory_hostname }}
port = {{ app_port }}
debug = {{ 'true' if (app_debug | default(false) | bool) else 'false' }}

{% if monitoring_enabled | default(false) | bool %}
[monitoring]
enabled = true
endpoint = {{ monitoring_endpoint }}
{% endif %}

{% for cidr in allowed_cidrs | default([]) | sort %}
[allow_{{ loop.index }}]
cidr = {{ cidr }}
{% endfor %}
~~~

`app.conf.j2` assumes the application reads this INI format and recognizes the keys and sections. Given validated input data:

~~~yaml
app_name: catalog
app_port: 9090
app_debug: false
monitoring_enabled: true
monitoring_endpoint: http://127.0.0.1:9100/metrics
allowed_cidrs:
  - 192.0.2.0/24
  - 198.51.100.0/24
~~~

The rendered content includes the sections matching the variables, while `{% if %}` and `{% for %}` do not appear in the destination file. The `sort` filter keeps element ordering stable across runs if the input has no guaranteed order.

**Do not overuse templates for complex computation.** Business logic, list normalization, data-type validation, or mandatory value checks should be resolved earlier via config variables, validation tasks, or appropriate filters. Templates are easier to test when focused mainly on **output formatting**.

### Required vs. Optional Variables

Some conventions:

~~~jinja2
{{ app_port | default(8080) }}
{{ app_domain | mandatory }}
{{ app_debug | default(false) | bool }}
~~~

- `default(8080)` works when falling back to port 8080 if unspecified is a valid policy.
- `mandatory` suits required inputs, though it **does not automatically validate** empty strings, null, data types, or whether a domain is well-formed.
- For flags like `app_debug: false`, `default(false)` preserves explicit values. Avoid `default(true, true)` if it could unexpectedly override false/0/empty values.

These examples do not mean every variable needs a default; decide clearly what **undefined**, `null`, and empty values mean to the application. If critical data is missing, fail the playbook early with `ansible.builtin.assert` rather than generating configs with placeholders.

## 8. Differences Between `inventory_hostname`, `ansible_host`, and Facts

When generating per-host configurations, choose the right identity/address type:

| Variable | Source | When to Use |
|---|---|---|
| `inventory_hostname` | Hostname in inventory | Logical identifier label, node naming |
| `ansible_host` | Connection variable declared in inventory or config | Address Ansible uses to connect; may be a management IP |
| `ansible_facts['hostname']` | Data gathered on managed node | Actual hostname reported by the OS |
| `ansible_facts['default_ipv4']['address']` | Network facts if gathered and an appropriate route exists | Network address detected from system state |
| `hostvars[...]` | Variable context of another host in inventory | Referencing another host's data; know its source and freshness |

Some machines separate management IPs from application-serving IPs. Putting `ansible_host` into `listen` or upstream definitions can therefore be wrong. Choose a dedicated domain variable, such as `web_bind_address` or `backend_service_address`, if that is what the application needs.

Example template requiring a bind address:

~~~jinja2
listen {{ web_bind_address }}:{{ web_listen_port }};
~~~

To use OS-level data, the playbook must ensure facts are gathered:

~~~yaml
- name: Verify facts needed by template
  ansible.builtin.assert:
    that:
      - "'default_ipv4' in (ansible_facts | default({}))"
      - "'address' in (ansible_facts['default_ipv4'] | default({}))"
    fail_msg: "Missing suitable IPv4 fact; check gather_facts and network config"
~~~

If `gather_facts: false`, these facts may be absent or stale from cache. Even with `gather_facts: true`, a host without a default IPv4 route can still lack the key. Especially after network changes or when caching is enabled, gather fresh facts before deciding.

### Need Data from Another Host?

For example, `hostvars['db01.example.internal']` can hold inventory variables for the DB host. However, DB **OS/network facts** are not guaranteed to be populated if the playbook only runs against the web group. If you only need the DB service endpoint, declaring a variable like `db_endpoint` or using service discovery is usually better than depending on another host's potentially ungathered facts.

## 9. Structured Data: Generating JSON/YAML Safely

When a template produces JSON, YAML, or another configuration language with specific escaping rules, **do not concatenate strings arbitrarily**.

Example JSON template:

~~~jinja2
{
  "node": {{ inventory_hostname | to_json }},
  "port": {{ web_listen_port | to_json }},
  "debug": {{ (web_debug | default(false) | bool) | to_json }}
}
~~~

The `to_json` filter renders values with proper JSON quoting/escaping, preventing errors when strings contain special characters. For YAML, use `to_nice_yaml` or an appropriate serializer rather than manually indenting nested structures.

These filters **only guarantee data representation**, not schema validity, value ranges, or application semantics. For example, a JSON port still needs to be a valid integer, and a network address must still fall within accepted bounds.

For Nginx, shell, or INI configs, **JSON escaping is not automatically appropriate**. The `quote` filter is designed for shell quoting contexts, not as a "universal anti-injection filter". Enforce input constraints matching the target syntax and use real tool validation.

### Whitespace, Ordering, and Newlines

Jinja2 produces text, so whitespace and newlines are part of the output. Some parsers ignore free whitespace; formats like YAML or Python are indentation-sensitive.

Factors to control:

- `trim_blocks` and `lstrip_blocks` when template whitespace needs adjustment as supported by the module.
- `-{% ... %}`/`{% ... -%}` or Jinja2 whitespace trimming when avoiding extra blank lines; use carefully so configuration lines are not accidentally joined.
- Element ordering: when generating from collections, enforce stable ordering to avoid spurious diffs.
- `newline_sequence` and encoding if the reading service requires a specific newline/encoding standard.

Inspect **the rendered file content** on at least two sample hosts, not just the source template.

## 10. Protecting Secrets and Preventing Leaks via Diff or Backups

Templates may include DB passwords, tokens, private keys, or API keys. This class of data requires dedicated handling.

Example task containing sensitive configuration:

~~~yaml
- name: Generate service-only credentials file
  ansible.builtin.template:
    src: templates/credentials.ini.j2
    dest: /etc/myapp/credentials.ini
    owner: root
    group: root
    mode: "0600"
    backup: false
  no_log: true
  become: true
~~~

This illustrates syntax; `credentials.ini.j2` must be authored by the administrator with the fields the application actually requires. Secrets should come from **Ansible Vault or an appropriate secrets manager**, with clear access control over who/which machines can decrypt.

Key points:

1. **`no_log: true` reduces risk of secrets appearing in task output**, yet does not protect secrets elsewhere: the destination file, prior backups, application logs, or root-privileged users still require management.
2. **`--diff` can display configuration content** unless controlled. For secret-bearing files, apply dedicated logging policies and check/diff execution rules.
3. **`backup: true` can retain old secrets** in backup files on managed nodes. Do not enable backups by default for password files.
4. Templates may be rendered on the control node, so controller access controls, memory, workspace, and tool output matter too.
5. Never store real secrets in plaintext `group_vars`/`host_vars` files in Git. Vault encrypts data at rest, but does not replace key lifecycle and authorization controls.

If a template consumes untrusted data from APIs, pipeline variables, or external sources, validate values before embedding them into configuration syntax. By default, Jinja2 in `ansible.builtin.template` targets plain-text configs, **not HTML auto-escaping** or injection protection for every format.

## 11. Previewing, Canary Deployment, and Real Verification

A common operational sequence:

1. **Confirm scope:** do inventory, groups, host vars, and `--limit` match the target?
2. **Validate variables:** are server names, ports, feature flags, and required variables valid?
3. **Check playbook syntax:** run `--syntax-check`, understanding it does not fully render every per-host template.
4. **Preview expected changes:** use `--check --diff` on an authorized host, reviewing both rendered content and metadata.
5. **Canary deployment:** apply on a canary; inspect validation, handler reload, and endpoint health.
6. **Controlled rollout:** once the canary meets criteria, update remaining hosts and check system health.

Illustrative commands:

~~~bash
# Check exact hosts in the deployment batch
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal' --list-hosts

# Check playbook-level syntax
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --syntax-check

# Evaluate predicted changes on canary machine
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal' --check --diff

# Execute for real after approval
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal'
~~~

`--check` simulates changes within module limits; it does not guarantee all tasks or applications will behave identically in a real run. For example, if the Nginx package is not yet installed, check mode may **predict** installing the package without an actual `nginx` binary present to run `validate`, making check/validation differ from a real run once the package is installed. Distinguish simulation limitations from genuine configuration errors.

After deployment:

~~~bash
# Run from control node; does not automatically prove external HTTP reachability
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  -m ansible.builtin.command \
  -a '/usr/sbin/nginx -t'
~~~

The command above may need permission to read relevant config and log files; add `-b` if operational policy requires it and the account is authorized. Passing syntax checks does not replace checking service status and HTTP along the real user request path.

### Meaning of `PLAY RECAP`

A run might report:

~~~text
PLAY RECAP ************************************************************
web01.example.internal : ok=7 changed=2 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

This is **purely illustrative**. `changed=2` does not mean two hosts or two files were updated; it counts task results that Ansible reported as changed. `failed=0` does not prove the configuration satisfies every business requirement. Post-checks via `uri`, application state checks, and post-deployment monitoring remain necessary.

When rerunning with identical variables and template content, a `template` task typically reports `ok` if the destination file already matches in content and managed attributes. That demonstrates **idempotence**. If every run reports `changed` despite no change in requirements, inspect unstable variables, list ordering, line endings, or content generated from timestamps/randomness.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Could not find or access ...` on `src` | Wrong template path, role layout, or controller search path | Check `templates/` location and `src` path |
| Template error `'variable' is undefined` | Variable undeclared or misspelled | Check `group_vars`/`host_vars`, use `assert`/`mandatory` |
| Two hosts unexpectedly get identical content | `host_vars` not loaded; shared value overridden by `-e`/other source | Check inventory hostname and effective variables |
| Destination file has wrong owner/mode | Missing `become`, wrong `mode` type, or conflicting config | Set owner/group/mode explicitly; check privileges |
| Nginx rejects configuration | Rendered file has syntax error or invalid `server_name`/`listen` | Use `validate`, inspect real Nginx, recover per procedure |
| File changed but app uses old config | Handler not notified, not flushed, or reload failed | Check `notify`, handler, and post-reload verification |
| Template always reports `changed` | Input data changes each run, unstable ordering, fluctuating whitespace/newlines | Avoid random timestamps, normalize inputs, inspect diff |
| `--check` results differ from real run | Module or validator requires resources created during real run | Understand check mode limits; run controlled canary |
| `--diff`/backup exposes secrets | Sensitive file contents printed to logs or saved in backup | Use `no_log`, file permissions, Vault, and backup/log policies |
| Template uses `ansible_facts[...]` but lacks data | Gathering disabled, facts missing/stale, or host lacks that fact | Gather/verify needed facts before rendering |
| Endpoint still fails even though `validate` passed | Syntax check succeeded, yet service not reloaded or backend app broken | Post-verify HTTP, service, dependencies, and real path |

### Templates in Roles

When refactoring into a role, place the template at `roles/web_server/templates/nginx.conf.j2` and the task in `roles/web_server/tasks/main.yml`:

~~~yaml
- name: Render Nginx configuration from role
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    owner: root
    group: root
    mode: "0644"
    validate: "/usr/sbin/nginx -t -c %s"
  notify: Reload Nginx
~~~

Inside a role, `src: nginx.conf.j2` is normally resolved in the role's `templates/` directory via Ansible's search path. Default values can live in `roles/web_server/defaults/main.yml` for role users to override in inventory. If the role uses handlers, the handler must exist and be loaded so the name in `notify` matches.

## 13. Practice Exercises and Self-Check

### Exercise A — Predict Per-Host Output

Given template:

~~~jinja2
[server]
name = {{ inventory_hostname }}
port = {{ app_port }}
environment = {{ app_environment | default('development') }}
~~~

Inventory has two hosts; `group_vars/web.yml` declares:

~~~yaml
app_port: 8080
app_environment: staging
~~~

`host_vars/web02.example.internal.yml` overrides:

~~~yaml
app_port: 8082
~~~

**Question:** Where does the rendered content differ between `web01.example.internal` and `web02.example.internal`?

**Hint:** `name` matches each inventory hostname. `port` is 8080 for `web01` and 8082 for `web02`. `environment` is staging on both because the group provides the variable, so `default('development')` is not used.

### Exercise B — Choose the File Management Approach

For each goal, select an approach and explain why:

1. Copy an identical public CA certificate file to 30 machines.
2. Create `nginx.conf` using per-host `listen` and `server_name`.
3. Ensure `/opt/catalog` directory has mode `0755`.
4. Protect a file containing an API token so only root can read it.
5. Nginx must reload only when configuration content actually changes.

**Hint:** (1) `copy`; (2) `template`; (3) `file`; (4) template combined with protected secret source, mode `0600`, `no_log`, and backup policy; (5) `template` with `notify` to a reload handler, plus validation and post-verification.

### Exercise C — Spot Issues in a Playbook

~~~yaml
- name: Generate application config file
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/myapp/app.conf
    mode: 644
  notify: Reload myapp
~~~

**Question:** What should be checked before applying this in production?

**Hint:** `mode: 644` is not quoted as recommended; verify owner/group, privilege escalation, required variables, content validation via application tooling if available, existence of the `Reload myapp` handler, and post-verification. If the config holds secrets, `mode "0644"` may also be too broad; apply a dedicated security policy.

### Review Questions

1. On which machines do `src` and `dest` of `ansible.builtin.template` reside?
2. Why can `inventory_hostname` differ from `ansible_host` and the OS-reported hostname?
3. Why is `validate: "/usr/sbin/nginx -t -c %s"` not suitable for every Nginx fragment?
4. Why call `meta: flush_handlers` before post-verification in an example with handlers?
5. Can you conclude a secret-bearing file is safe simply because the task uses `no_log`? Why or why not?
6. If `--check --diff` reports no errors, does that prove the real run and application will work properly?

**Answer hints:** (1) `src` on control node, `dest` on managed node. (2) They have distinct sources and roles: inventory identifier, connection address, OS info. (3) The command expects a complete config; a fragment may need surrounding context. (4) To apply the reload before calling the endpoint. (5) No; file permissions, backups, logs, secret sources, and authorized access still matter. (6) No; check mode has limitations and post-verification after the real run is essential.

**Takeaway:** Use **one shared template with the right variables per host**, validate inputs before rendering, manage owner/group/mode explicitly, validate configurations, reload only on change, and post-verify on the exact selected hosts. That turns Jinja2 templates into a repeatable, controllable configuration management workflow in Ansible.
