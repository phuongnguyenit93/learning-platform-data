# Designing `group_vars` and `host_vars` to Avoid Unnecessary Duplication

## 1. The Problem: Many Machines, Many Environments, One Reliable Configuration Source

In infrastructure management with Ansible, the inventory specifies **which machines** will be managed; `group_vars` and `host_vars` describe **which configuration** applies to each group or host. As the number of machines grows, an easy-to-start but hard-to-maintain approach is copying the same set of variables into every host or every environment. Consequently, a small change—such as changing an application port or updating a health check path—requires editing dozens of files. Missing just one file can leave a playbook producing inconsistent state.

Suppose a DevOps team operates the `catalog` application in **staging** and **production**:

- Both environments run the web service with default port `8080` and health check path `/health`.
- Staging uses log level `debug`; production uses `warning`.
- A single web host in staging must run on port `8181` due to compatibility testing.
- Database servers share the same connection port, and do not need web-only variables.

Good design means **declaring each value at the narrowest scope that can be reasonably shared**, adding only the differences at the environment or host level. This is the foundation of organizing inventories, connections, playbooks, roles, Jinja2, and pre-run change verification consistently across multiple hosts in module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`.

After this lesson, you will know how to:

1. Organize `group_vars/all`, functional group variables, environment variables, and `host_vars`.
2. Design group hierarchies to leverage variable inheritance rules instead of copying.
3. Predict variable precedence when a host belongs to multiple groups or is defined across multiple sources.
4. Avoid common pitfalls such as overwriting whole dictionaries, colliding variable names, and placing variables too broadly.
5. Inspect effective per-host configuration with `ansible-inventory` before running a playbook.

## 2. Distinguishing Four Variable Layers in an Inventory

| Location | Scope | What to Store | Examples |
| --- | --- | --- | --- |
| `group_vars/all.yml` | All hosts in the loaded inventory | Values truly common to every machine in the project scope | `service_name`, common timezone |
| `group_vars/webservers.yml` or `group_vars/dbservers.yml` | Hosts in a functional group | Values shared by one machine role | `app_listen_port`, `db_listen_port` |
| `group_vars/staging.yml`, `group_vars/production.yml` | Hosts in an environment group | Values that differ by environment | `deploy_env`, `app_log_level` |
| `host_vars/<inventory_hostname>.yml` | One specific host | Exceptions with a clear justification | Temporary port on `stage-web-02` |

`group_vars` and `host_vars` are not keywords written inside a playbook. They are directory and file conventions loaded by Ansible's `host_group_vars` vars plugin. Files can use `.yml`, `.yaml`, `.json`, or no extension when matching plugin configuration; the examples in this lesson use YAML.

For customizable **role** configuration variables, general defaults should typically live in `roles/<role>/defaults/main.yml`, while environment- or inventory-dependent values go into `group_vars`. This keeps roles reusable across multiple projects without forcing every inventory to duplicate role defaults.

**Selection rule:** if a value needs to change for all machines in a group, it belongs in group variables; if only one machine differs from its group, use `host_vars`; if multiple machines end up copying the same exception, consider creating a new group with a meaningful business/operational name.

## 3. Directory Structure Keeping Shared Values in One Place

A maintainable project layout:

```text
ansible-project/
├── verify.yml
├── site.yml
├── group_vars/
│   ├── all.yml                # Project-wide shared defaults
│   ├── webservers.yml         # Shared for webservers across all environments
│   └── dbservers.yml          # Shared for dbservers across all environments
└── inventories/
    ├── staging/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   └── staging.yml    # Variables for staging environment only
    │   └── host_vars/
    │       └── stage-web-02.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── production.yml # Variables for production environment only
```

This design uses **two valid variable sources**:

- `group_vars/` placed next to playbooks (`verify.yml`, `site.yml`): stores configurations shared across multiple inventories.
- `group_vars/` and `host_vars/` placed next to the inventory file: stores configurations specific to an environment or host.

Under the default behavior of `host_group_vars`, `ansible-playbook` looks up matching variables from both the inventory location and the playbook directory. For other commands like `ansible-inventory`, pass `--playbook-dir` explicitly when you need to load variables placed next to playbooks. Do not define the same variable name in both places expecting them to merge automatically: the higher-precedence variable will override the other.

Group inheritance diagram for this example:

```mermaid
flowchart TD
    A["all: shared configuration"] --> B["staging or production: environment config"]
    B --> C["webservers: web configuration"]
    B --> D["dbservers: database configuration"]
    C --> E["Web host: host_vars exception if any"]
    D --> F["Database host"]
```

The path from `all` to a host illustrates **inheritance layers**. Ansible collects inventory variables for each host prior to running tasks; for identically named values, child layers override parent layers according to precedence rules.

## 4. Building Staging and Production Inventories

### 4.1. Staging Inventory

File `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    staging:
      children:
        webservers:
          hosts:
            stage-web-01:
              ansible_host: 192.0.2.11
            stage-web-02:
              ansible_host: 192.0.2.12
        dbservers:
          hosts:
            stage-db-01:
              ansible_host: 192.0.2.21
```

### 4.2. Production Inventory

File `inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    production:
      children:
        webservers:
          hosts:
            prod-web-01:
              ansible_host: 192.0.2.101
            prod-web-02:
              ansible_host: 192.0.2.102
        dbservers:
          hosts:
            prod-db-01:
              ansible_host: 192.0.2.121
```

The `192.0.2.0/24` addresses in these examples belong to a documentation range; replace them with real IP addresses or DNS names when applying. In practice, `ansible_host` determines the connection target, while `stage-web-01` is the `inventory_hostname` used by Ansible to locate `host_vars/stage-web-01.yml` if it exists.

In staging, `webservers` is a **child** group of `staging`. Thus, a host in `webservers` receives variables from `all`, `staging`, `webservers`, and its own host vars if present. Similarly in production, a host receives variables from `all`, `production`, and its functional group.

To avoid accidentally mixing two environments in a single run, pass only the intended inventory each time:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

Ansible supports reading multiple inventory sources simultaneously. However, if staging and production are loaded together unintentionally, identically named groups such as `webservers` will contain hosts from both environments; a playbook targeting `hosts: webservers` could then impact both. Always verify `--graph` and `--limit` in live workflows.

## 5. Write Shared Variables Once, Declare Only Differences

### 5.1. Project-Wide Shared Variables

File `group_vars/all.yml` next to the playbook:

```yaml
---
service_name: catalog
service_timezone: UTC
```

These are two values needed by every host across both inventories. If a variable only makes sense for web servers, do not put it in `all` merely for convenience.

### 5.2. Functional Group Shared Variables

File `group_vars/webservers.yml`:

```yaml
---
app_listen_port: 8080
app_healthcheck_path: /health
```

File `group_vars/dbservers.yml`:

```yaml
---
db_listen_port: 5432
db_backup_enabled: true
```

Thus, staging and production both inherit the same default web port without duplicating `app_listen_port: 8080` in both inventory folders. Database machines do not receive `app_listen_port` because they do not belong to the `webservers` group.

### 5.3. Environment Variables

File `inventories/staging/group_vars/staging.yml`:

```yaml
---
deploy_env: staging
app_log_level: debug
```

File `inventories/production/group_vars/production.yml`:

```yaml
---
deploy_env: production
app_log_level: warning
```

Only the two values that actually differ are declared per environment. Since both use `/health`, there is no need to repeat that variable. If security rules, maintenance windows, or endpoints differ by environment, place them in these files when they reasonably apply to all hosts in the group.

### 5.4. Single-Host Exception

File `inventories/staging/host_vars/stage-web-02.yml`:

```yaml
---
# Temporary exception: compatibility testing with a side-by-side application.
app_listen_port: 8181
```

When running on `stage-web-02`, this value overrides `app_listen_port: 8080` from `webservers`. There is no need to copy `service_name`, `app_healthcheck_path`, `deploy_env`, or `app_log_level` into this host file.

### Expected Effective Configuration

| Host | `service_name` | `deploy_env` | `app_log_level` | `app_listen_port` |
| --- | --- | --- | --- | ---: |
| `stage-web-01` | `catalog` | `staging` | `debug` | 8080 |
| `stage-web-02` | `catalog` | `staging` | `debug` | 8181 |
| `prod-web-01` | `catalog` | `production` | `warning` | 8080 |
| `prod-web-02` | `catalog` | `production` | `warning` | 8080 |

If the health check path needs to change for **all webservers**, edit one place: `group_vars/webservers.yml`. If the log level needs to change **only in production**, edit `inventories/production/group_vars/production.yml`. Once the port exception on `stage-web-02` is no longer needed, delete that exception declaration and the host automatically falls back to the group value.

## 6. Understanding Exact Variable Precedence

For inventory variables, Ansible generally resolves values from lowest to highest precedence:

```text
all  <  parent group  <  child group  <  host
```

For `stage-web-02`:

1. `all` provides `service_name: catalog`.
2. `staging` adds `deploy_env: staging` and `app_log_level: debug`.
3. `webservers` adds `app_listen_port: 8080`.
4. `host_vars/stage-web-02.yml` specifically overrides `app_listen_port` to `8181`.

This is the **order of inventory layers**. Beyond inventory, Ansible has other precedence sources: `roles/*/defaults/main.yml` is generally lower than inventory variables; `play vars` and many task/role-level variables can override inventory; variables passed with `-e` (`extra vars`) have very high precedence. Therefore, when debugging a variable, do not only check `host_vars`—also verify whether a playbook or role declares the same name.

### A Host Belonging to Multiple Sibling Groups

Suppose a host belongs to both `webservers` and `monitoring_agents`, and both sibling groups declare `app_listen_port`. Under default configuration, Ansible loads sibling groups in a deterministic order where one value overrides the other. By default this order is ASCII order by group name; when explicit control is needed, `ansible_group_priority` can be set **in the inventory source**, not inside `group_vars/`.

However, in new designs it is better to **avoid declaring the same variable with two different meanings across intersecting groups**. You can use more specific names like `web_app_listen_port` and `monitoring_agent_port`. If specialized configuration is needed for a group combination, create a clearly named group or pass values explicitly per role/host. Only use `ansible_group_priority` when you clearly understand the group relationships and document the reason.

## 7. Watch Out for Dictionaries: Ansible Replaces by Default, Not Deep-Merge

A common mistake is assuming Ansible automatically merges keys across dictionaries from `all` and a specific group.

Suppose `group_vars/all.yml` contains:

```yaml
---
app_settings:
  retries: 3
  timeout: 10
```

And `group_vars/webservers.yml` contains:

```yaml
---
app_settings:
  timeout: 20
```

With the default `hash_behaviour=replace` setting, on web hosts the `app_settings` value from the higher-precedence group **replaces the entire dictionary**. The result can leave only `timeout: 20`, dropping `retries: 3` contrary to common expectations.

### Approach 1: Use Independent Variables for Independent Values

`group_vars/all.yml`:

```yaml
---
app_retry_count: 3
app_request_timeout: 10
```

`group_vars/webservers.yml`:

```yaml
---
app_request_timeout: 20
```

`app_retry_count` stays `3`; only `app_request_timeout` is changed. This is usually the least surprising approach when the number of parameters is manageable.

### Approach 2: Merge Dictionaries Explicitly

If dictionary-based organization is required, place defaults and overrides under **two distinct names**:

`group_vars/all.yml`:

```yaml
---
app_settings_defaults:
  retries: 3
  timeout: 10
```

`group_vars/webservers.yml`:

```yaml
---
app_settings_overrides:
  timeout: 20
```

At the task or role using the configuration:

```yaml
- name: Display merged application configuration
  ansible.builtin.debug:
    var: app_settings_effective
  vars:
    app_settings_effective: >-
      {{ app_settings_defaults |
         combine(app_settings_overrides | default({}), recursive=True) }}
```

The result contains both `retries: 3` and `timeout: 20`. This lets you control the merge point explicitly with the Jinja2 `combine(recursive=True)` filter. If dictionaries also contain lists, decide on the list-handling policy (`list_merge`) rather than assuming lists merge as desired.

**Avoid enabling `hash_behaviour=merge` globally just to fix one case**, because it alters variable merging semantics broadly and makes playbooks harder to predict across differently configured controllers. Prefer expressing merge intent with `combine` right at the point of use.

## 8. Inspecting Effective Variables Without Modifying Target Hosts

Use `ansible-inventory` to inspect the result after Ansible loads the inventory and variable files. From `ansible-project/`:

```bash
# View group hierarchy in staging.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Read host variables, including group_vars next to the playbook via --playbook-dir.
ansible-inventory -i inventories/staging/hosts.yml \
  --playbook-dir . --host stage-web-01 --yaml

ansible-inventory -i inventories/staging/hosts.yml \
  --playbook-dir . --host stage-web-02 --yaml

ansible-inventory -i inventories/production/hosts.yml \
  --playbook-dir . --host prod-web-01 --yaml
```

Compare `app_listen_port`, `app_log_level`, and `deploy_env` against the table in Section 5. This check does not require Ansible to open SSH connections to managed nodes. Without `--playbook-dir`, inventory inspection commands may not load variable files located next to playbooks; the output would then omit shared variables even though `ansible-playbook` reads them.

### Configuration Contract Verification Playbook

Create `verify.yml` at the project root:

```yaml
---
- name: Verify inventory design before deployment
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Verify required variables and valid values
      ansible.builtin.assert:
        that:
          - deploy_env in ['staging', 'production']
          - service_name is defined
          - app_healthcheck_path is defined
          - app_listen_port | int >= 1
          - app_listen_port | int <= 65535
        fail_msg: "Invalid configuration for {{ inventory_hostname }}"

    - name: Display non-sensitive configuration for each host
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          env={{ deploy_env }}
          service={{ service_name }}
          port={{ app_listen_port }}
          health={{ app_healthcheck_path }}
```

Check syntax and run verification separately per environment:

```bash
ansible-playbook -i inventories/staging/hosts.yml verify.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml verify.yml --check

ansible-playbook -i inventories/production/hosts.yml verify.yml --syntax-check
ansible-playbook -i inventories/production/hosts.yml verify.yml --check
```

These two tasks only validate variables and print info without changing host configuration. When moving to a real deployment playbook, run with `--limit` to restrict hosts, plus `--check` and `--diff` where modules support them, before applying changes. Syntax checking does not replace runtime value checks; check mode also does not guarantee every module simulates everything completely.

**Caution with secrets:** `ansible-inventory --host` can display sensitive variables if they exist in the inventory. Never share outputs, CI logs, or screenshots containing tokens or passwords. In real environments, control access and use Ansible Vault or a secret manager for secret data.

## 9. When to Create a New Group Instead of Adding `host_vars`?

Suppose production has 30 web hosts, and 10 of them must use `app_listen_port: 9090` to serve a secondary application. If you duplicate `9090` into 10 `host_vars` files, future changes will require 10 edits.

Instead, create **a business-meaningful group** such as `web_api_workers` and set:

`group_vars/web_api_workers.yml`:

```yaml
---
app_listen_port: 9090
```

Assign the corresponding hosts to this group. When designing group relationships, clearly define which parent group `web_api_workers` belongs to and whether hosts still belong directly to `webservers`; if two sibling groups both define `app_listen_port`, the conflict rules in Section 6 apply. A clear approach is organizing `web_api_workers` as a child group of `webservers`, so the child group's variable intentionally overrides the parent's.

```mermaid
flowchart TD
    A[webservers] --> B[web_api_workers]
    A --> C[web_frontend_workers]
    B --> D[web-api-01]
    B --> E[web-api-02]
    C --> F[web-frontend-01]
```

This example underscores the rule: **if the same exception applies to multiple hosts sharing a stable characteristic, that characteristic should become a group**. `host_vars` remains appropriate for truly individual differences such as connection addresses, device names, or documented maintenance exceptions.

## 10. Common Design Mistakes

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Every host has a `host_vars` file with dozens of identical lines | Placing shared configuration at the host level | Move shared settings to `group_vars/all` or functional groups; keep only exceptions |
| Staging and production files are nearly identical | Copying configuration across environments | Move shared defaults to `group_vars` next to playbooks / role defaults; leave only differences |
| Variables from `group_vars/webservers.yml` do not appear | Wrong group name, host not in group, wrong file path, or command did not load playbook vars | Use `--graph`, check exact names, and pass `--playbook-dir` |
| Host receives an unexpected value | Host belongs to multiple groups with colliding variables; play/role/`-e` can also override | Inspect group tree, each declaration source, and precedence rules; rename variables if meanings differ |
| Dictionary variable loses default keys | `hash_behaviour=replace` | Use independent variables or `combine(recursive=True)` at the merge point |
| Running staging affects production | Loading multiple inventories at once or using overlapping group names without host restrictions | Select the right `-i` source, use `--graph`, `--limit`, and verify the host list |
| Passwords committed in `group_vars` | Plaintext YAML used for secrets | Use Ansible Vault / secret manager, access policies, and `no_log` where appropriate |
| Editing inventory value does not change role behavior | Role defines same-named variable in `vars/main.yml` or high-precedence task vars | Move customizable parameters to role defaults; inspect precedence order |
| `ansible-inventory --host` does not show shared variables next to the playbook | Missing `--playbook-dir` when running a CLI other than `ansible-playbook` | Specify `--playbook-dir .` or intentionally place variables in the inventory |

### Points to Review Periodically

1. Does any `host_vars` file share more than half its lines with other hosts? That may signal the need for a group.
2. Which configuration values appear identically in staging and production? Consolidate them into one shared place if they share the same contract.
3. Are any variables named too generically like `port`, `path`, or `user`, risking collisions between roles? Add specific prefixes.
4. Do any dictionaries rely on implicit merging behavior? Check `hash_behaviour` and express variable composition explicitly.
5. Do any variable files contain plaintext secrets or get printed in logs/debug output? Enforce secret controls before running against production.

## 11. Organizing Large Files Using Variable Directories

For groups with many variables, Ansible also supports `group_vars/<group_name>/` as a **directory** containing multiple files instead of a single `group_vars/<group_name>.yml` file. For example, as production configuration grows, you can switch to:

```text
inventories/production/group_vars/
└── production/
    ├── 10-runtime.yml
    ├── 20-monitoring.yml
    └── 90-secrets.yml
```

At that point, replace `production.yml` with the `production/` directory, avoiding two locations declaring the same variable. Files inside the directory hold variables for the same group and are loaded by Ansible in filename order; however, do not rely on filename ordering as an override mechanism for critical values. Split files by responsibility and avoid repeating the same variable name.

`90-secrets.yml` should only be an **Ansible Vault-encrypted file** or a secure secret reference pattern aligned with your organization's workflow. Never commit plaintext passwords hoping they are safe simply because they reside in `group_vars`. Vault protects data at rest; when tasks consume secrets, you must still protect logs, execution permissions, and output.

Do not split a group into many files prematurely. For 5–10 readable variables, a single `group_vars/webservers.yml` is usually clearer than many small files.

## 12. Hands-On Exercises

**Exercise 1 — Classify Variables.** For an application with 3 staging web hosts, 5 production web hosts, and 2 database hosts, decide where each variable belongs: application name, default web port, production log level, address of one test host, database port, and API token. Explain why each belongs in `all`, a group, a host, or a secret store.

**Exercise 2 — Trace an Override.** Add `app_listen_port: 9000` to `group_vars/all.yml` while keeping `8080` in `group_vars/webservers.yml` and `8181` in `host_vars/stage-web-02.yml`. Predict the values for `stage-web-01`, `stage-web-02`, and `prod-web-01`, then verify with `ansible-inventory --host --playbook-dir .`. Explain the roles of child groups and host vars.

**Exercise 3 — Eliminate Duplication.** Suppose five hosts use identical retry, timeout, and health check settings, but their `host_vars` files repeat the same lines. Consolidate the shared variables into the right group and leave only true exceptions; use `ansible-inventory` to compare before/after and confirm effective values did not change.

**Exercise 4 — Spot the Dictionary Pitfall.** Declare `app_settings` in both `all` and `webservers` as in Section 7. Observe the result and fix it using `combine(recursive=True)`. Note why the new structure is easier to verify.

**Exercise 5 — Protect Deployment Scope.** Run `--graph` separately for staging and production. Write syntax-check and check-mode commands for each environment; explain the risk if a pipeline passes both inventories at once while targeting `hosts: webservers`.

### Self-Assessment Questions

- Why should an exception affecting 12 hosts be considered for conversion into a group rather than keeping 12 `host_vars` files?
- Why does `group_vars/webservers.yml` only take effect if the inventory actually contains a matching `webservers` group?
- According to inventory rules, when the same variable appears in `all`, `staging`, `webservers`, and `stage-web-02`, which value has the highest precedence?
- Why might `group_vars/all.yml` in the playbook directory not appear when running `ansible-inventory` without `--playbook-dir`?
- When should you use multiple scalar variables vs. `combine(recursive=True)` to merge dictionaries?

## 13. Operational Conclusion

A good `group_vars` and `host_vars` structure reflects **the actual similarities and differences of your infrastructure**, not file-copying habits. Place shared values in `all` or functional groups, environment values in environment groups, and exceptions at the host level; separate roles using clear variable names. Inspect merged per-host variables with `ansible-inventory`, verify host scope with `--graph`, and proceed to executing changes only after running appropriate playbook checks. This reduces edit points, limits unintended drift, and enables consistent multi-host management.

### Official References

- [Ansible: How to build your inventory — group vars, host vars, and group inheritance](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible: Using variables — precedence and variable scope](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: Sample Ansible setup — inventory structure by environment](https://docs.ansible.com/projects/ansible/latest/tips_tricks/sample_setup.html)
- [Ansible: Inventory CLI — inspecting variables per host](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible: Vault — protecting secret variables](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
