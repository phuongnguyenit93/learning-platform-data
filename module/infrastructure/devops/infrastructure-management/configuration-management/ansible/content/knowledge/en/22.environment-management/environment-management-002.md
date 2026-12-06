# Separating Shared Configuration from Environment-Specific Differences

In infrastructure management with Ansible, the same playbook can be used to configure servers in **development**, **staging**, and **production**. These environments typically require the same deployment workflow: creating configuration directories, rendering Jinja2 templates, ensuring access permissions, and managing services. However, host addresses, ports, endpoints, log levels, instance counts, and secrets differ per environment.

If you duplicate the entire playbook for each environment, every bug fix must be applied in multiple places. If you hardcode production configuration into a role, test runs might accidentally touch real resources. A more sustainable organization is to **keep shared automation logic and defaults in one place, and place environment-specific data in the inventory and variable files corresponding to each environment**.

This lesson belongs to the **Environment Management** chapter of the Ansible module, connecting inventories, playbooks, roles, Jinja2 variables, Vault, and pre-deployment change verification before applying changes across multiple hosts.

After this lesson, you will be able to:

- Distinguish **shared logic**, **default values**, and **environment-specific values**.
- Design separate inventories for development, staging, and production while still sharing a single playbook/role.
- Place variables in `defaults/main.yml`, `group_vars`, `host_vars`, or shared variable files according to their purpose.
- Understand variable precedence and prevent unintended configuration overrides.
- Protect environment-specific secrets with Ansible Vault and deploy safely using `--check`, `--diff`, and `--limit`.

## 1. Three Layers to Separate

The simplest model has three layers:

| Layer | Question to Answer | Examples | Where to Place |
| --- | --- | --- | --- |
| **Shared logic** | What steps need to be performed? | Create directories, render configs, validate inputs, manage services | `roles/`, `playbooks/`, `templates/` |
| **Default values** | If an environment does not specify otherwise, what should be chosen? | Port `8080`, enable metrics, log level `info` | `roles/<role>/defaults/main.yml` |
| **Environment differences** | How do dev, staging, and prod differ? | Endpoints, log levels, ports, experimental features | `inventories/<env>/group_vars/`, `host_vars/` |

For secret data, add a **separately managed secrets** layer such as files encrypted with Ansible Vault or an authorized secret management system. Never place plaintext passwords and tokens in regular variable files.

```mermaid
flowchart TD
    P["One deployment playbook"] --> R["Shared role"]
    R --> D["defaults: standard values"]
    E{"Select inventory"} --> V["development: dev variables"]
    E --> S["staging: staging variables"]
    E --> X["production: prod variables"]
    D --> T["Effective configuration per host"]
    V --> T
    S --> T
    X --> T
    T --> F["Ansible tasks + Jinja2 templates"]
```

This diagram illustrates **data sources composing configuration**; it does not mean Ansible automatically deep-merges every dictionary: whether values replace or merge depends on how variables are declared and which filters are used.

### Design Principles

1. Keep a **single source of truth** for the same configuration operation.
2. Declare only **what actually changes** inside an environment's inventory.
3. Required environment-specific values must be validated early, never silently defaulting to production.
4. Variable names should be clearly scoped, e.g., `webapp_port` and `webapp_public_url` instead of `port` or `url`.
5. Run commands that verify the inventory and preview expected changes before every live execution.

## 2. Illustrative Project Structure

Suppose an organization operates the `example-webapp` application across three separate machine groups. We use the same `webapp` role and the same `deploy.yml` playbook. Only the inventory and environment variable groups change.

```text
ansible-project/
├── ansible.cfg
├── playbooks/
│   └── deploy.yml
├── roles/
│   └── webapp/
│       ├── defaults/
│       │   └── main.yml
│       ├── tasks/
│       │   └── main.yml
│       └── templates/
│           └── app.conf.j2
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── web/
    │           └── vars.yml
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── web/
    │           └── vars.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── web/
                └── vars.yml
```

At the project root, `ansible.cfg` only configures the roles path. We **do not set the production inventory as default**; every command execution must explicitly specify its target inventory.

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

Run Ansible commands from the `ansible-project/` directory so the tool finds the right `ansible.cfg` and relative paths. If Ansible configuration exists elsewhere or via the `ANSIBLE_CONFIG` environment variable, verify which configuration file is actually in use.

> The IP addresses and hostnames below are **illustrative data** from documentation ranges. You must replace them with an inventory for your lab or authorized infrastructure before connecting.

## 3. Organizing Separate Inventories per Environment

The inventory tells Ansible **which machines to act upon**. Separating inventories enables the same playbook to select the right set of hosts and variables for each environment.

**`inventories/development/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        dev-web-01:
          ansible_host: 192.0.2.10
          ansible_user: automation
```

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        stg-web-01:
          ansible_host: 198.51.100.10
          ansible_user: automation
```

**`inventories/production/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        prod-web-01:
          ansible_host: 203.0.113.10
          ansible_user: automation
```

All three inventories have the `web` group, so the same playbook targeting `hosts: web` operates on the exact hosts in the inventory specified via `-i`.

Illustrative table:

| Inventory Selection Flag | Selected Host | Target |
| --- | --- | --- |
| `-i inventories/development/hosts.yml` | `dev-web-01` | Development |
| `-i inventories/staging/hosts.yml` | `stg-web-01` | Integration testing |
| `-i inventories/production/hosts.yml` | `prod-web-01` | Live operations |

Do not use a `production` group name across all three if the playbook is expected to run with `hosts: web`. Groups should represent **machine roles** (web, database, worker); the inventory path represents the **environment**. If grouping by both role and region is needed, model that explicitly in the inventory.

## 4. Placing Shared Configuration in Role Defaults

The `webapp` role contains default values suitable for all environments. They have low precedence, allowing variables from the inventory to override them when needed.

**`roles/webapp/defaults/main.yml`**

```yaml
---
webapp_name: example-webapp
webapp_port: 8080
webapp_log_level: info
webapp_metrics_enabled: true
webapp_config_dir: /etc/example-webapp
```

Where:

- `webapp_name` defines the application name in the configuration file.
- `webapp_port` is the default port, which can be changed in development.
- `webapp_log_level` is the standard log level; development might need `debug`.
- `webapp_metrics_enabled` is the agreed-upon common policy.
- `webapp_config_dir` describes where configuration is stored on the target host.

In particular, we **do not put `webapp_public_url` in defaults** because the endpoint must be explicitly provided for each environment. If missing, the role will fail immediately during input validation.

Putting shared values in role defaults works well for variables belonging to the **role's contract**. Certain values shared across multiple roles can be placed in `group_vars/all` or a dedicated shared variable file; see Section 9 to avoid precedence confusion.

## 5. Recording Only Differences in `group_vars`

Ansible automatically looks up variables for a group inside `group_vars` located next to the inventory or in an appropriate playbook path, depending on active vars plugins. When placed in a separate inventory directory, each environment shares the group name `web` while keeping independent variable sources.

**`inventories/development/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://dev.example.invalid
webapp_port: 8081
webapp_log_level: debug
```

**`inventories/staging/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://staging.example.invalid
webapp_log_level: info
```

**`inventories/production/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://www.example.invalid
webapp_log_level: warning
```

The `example.invalid` URLs are placeholders and do not represent real endpoints.

Observe how Ansible produces the effective configuration:

| Variable | Shared Value | Development | Staging | Production |
| --- | --- | --- | --- | --- |
| `webapp_name` | `example-webapp` | Keeps default | Keeps default | Keeps default |
| `webapp_port` | `8080` | **8081** | 8080 | 8080 |
| `webapp_log_level` | `info` | **debug** | info | **warning** |
| `webapp_metrics_enabled` | `true` | true | true | true |
| `webapp_public_url` | No default | `dev.example.invalid` | `staging.example.invalid` | `www.example.invalid` |

Duplication is reduced: each inventory only declares its specific URL and the values that truly change. When updating the application name or metrics policy, the operations team edits a single place in role defaults.

**Keep in mind:** The table above describes the result when no higher-precedence variable source overrides it. If the playbook passes different `vars` or the command line uses `-e`, the effective value can change; see Section 8.

## 6. Using One Role and One Playbook for Every Environment

Role tasks contain no `if dev` / `if prod` branches just to swap values that can already be passed through variables.

**`roles/webapp/tasks/main.yml`**

```yaml
---
- name: Validate required configuration data
  ansible.builtin.assert:
    that:
      - webapp_public_url is defined
      - webapp_public_url | default('') | length > 0
      - webapp_port | int >= 1
      - webapp_port | int <= 65535
    fail_msg: "Missing environment URL or invalid application port"

- name: Ensure configuration directory exists
  ansible.builtin.file:
    path: "{{ webapp_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Generate application configuration from shared template
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ webapp_config_dir }}/app.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/webapp/templates/app.conf.j2`**

```jinja2
app_name = {{ webapp_name }}
listen_port = {{ webapp_port }}
public_url = {{ webapp_public_url }}
log_level = {{ webapp_log_level }}
metrics_enabled = {{ webapp_metrics_enabled | bool | ternary('true', 'false') }}
```

**`playbooks/deploy.yml`**

```yaml
---
- name: Generate configuration for the web group
  hosts: web
  become: true
  gather_facts: false

  roles:
    - role: webapp
```

The playbook stays unchanged whether deploying to development, staging, or production. Each targeted host receives the variable set from its corresponding inventory; Jinja2 renders different content while directory creation and templating logic remain identical.

Example expected configuration for development:

```ini
app_name = example-webapp
listen_port = 8081
public_url = https://dev.example.invalid
log_level = debug
metrics_enabled = true
```

For production, the differing lines will be:

```ini
listen_port = 8080
public_url = https://www.example.invalid
log_level = warning
```

This example only demonstrates **generating a configuration file**. There are no tasks for installing an application or enabling an actual service, because real service names and configuration file formats depend on the software being managed. When adding a real service, use handlers to conditionally reload/restart after template changes.

### Why Validate Data at the Beginning of the Role?

A common mistake is omitting `webapp_public_url` in production. If `default('https://dev.example.invalid')` were used for this variable, production configuration could silently point to dev. `assert` forces the pipeline to stop with a clear error message.

For variables that are safe to default, such as `webapp_port`, using defaults makes sense. For **required endpoints, secrets, cluster names, or routing information**, explicit declaration should generally be enforced.

## 7. One Playbook, Three Controlled Executions

From the project root directory, you can inspect the inventory without connecting to hosts:

```bash
# Inspect target hosts in development
ansible-inventory -i inventories/development/hosts.yml --graph

# View aggregated inventory variables for a development host
ansible-inventory -i inventories/development/hosts.yml --host dev-web-01

# Preview production scope before running the playbook
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/deploy.yml --list-hosts
```

`ansible-inventory --host` displays resolved inventory variables for a host. It is **not a complete list of every variable that may appear during playbook execution**: variables in role defaults, certain play vars, or values computed at runtime may not appear here.

Next are syntax checking and dry-run simulation steps:

```bash
# Development
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --syntax-check

ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --check --diff

# Production: simulate only on a selected host
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/deploy.yml --check --diff --limit prod-web-01
```

`--syntax-check` verifies that the playbook can be parsed; it does not prove target hosts are reachable or that tasks will succeed. `--check` attempts to simulate changes; `--diff` shows differences for supported modules. These checks may still require connectivity and privileges on real hosts; the illustrative IPs in Section 3 will not be reachable.

After replacing the inventory with real authorized test hosts, obtaining permissions, and reviewing the checks, a live run on **development** could be:

```bash
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --limit dev-web-01
```

When applying across multiple hosts, you can add `serial` to the play to roll out in batches instead of affecting the entire fleet at once:

```yaml
- name: Configure web group in batches
  hosts: web
  become: true
  gather_facts: false
  serial: 1

  roles:
    - role: webapp
```

`serial: 1` limits the number of hosts per play batch, but does not replace dependency checks or service readiness checks.

## 8. Understanding Variable Precedence to Avoid Unexpected Overrides

Ansible has a multi-level **variable precedence** system. For environment separation, the common relationships to remember are:

```text
Role defaults (low)
    ↓
Inventory group_vars/all
    ↓
Inventory group_vars/<group>
    ↓
Inventory host_vars/<host>
    ↓
Play vars / vars_files and certain role vars
    ↓
Extra vars via -e (very high)
```

This is a **simplified diagram**, not Ansible's complete official precedence list. Other levels include facts, play/block/task vars, include vars, role parameters, and registered variables; consult the full precedence table when handling complex scenarios.

In our example:

- `roles/webapp/defaults/main.yml` provides `webapp_port: 8080`.
- `inventories/development/group_vars/web/vars.yml` declares `webapp_port: 8081`, so **development gets 8081**.
- If `inventories/development/host_vars/dev-web-01.yml` declares `webapp_port: 8090`, that host receives **8090**.
- If the operator passes `-e webapp_port=9000`, the extra var has very high precedence and can win over the earlier values.

To check which value the system uses, identify the **declaration source and precedence level** rather than searching for a variable name in a single file.

### When Should `host_vars` Be Used?

When one host is genuinely special—for example, only `dev-web-01` needs a different port to run two versions side by side—you can define:

**`inventories/development/host_vars/dev-web-01.yml`**

```yaml
---
webapp_port: 8090
```

Do not use `host_vars` for differences that apply to an entire group or environment: in those cases `group_vars` is easier to inspect and maintain. Also avoid creating a host override as a quick patch when the real cause is an incorrect shared configuration.

### Be Careful with `group_vars` in Two Locations

Ansible can search for `group_vars` next to the inventory and next to the playbook directory. If the same variable is declared in both, one source may override the other according to loading and precedence rules. To avoid confusion, the example in this lesson places **environment variables directly under the inventory directory**, while role defaults live in `defaults/main.yml`. If a project also uses `group_vars` next to the playbook, clearly define which variables are allowed there.

## 9. When Shared Configuration Is a Dictionary: Overriding vs. Merging

Some systems have many nested options:

```yaml
webapp_config:
  server:
    port: 8080
  logging:
    level: info
    json: true
  features:
    metrics: true
    preview: false
```

If you put the entire `webapp_config` dictionary in role defaults and then declare only:

```yaml
webapp_config:
  logging:
    level: debug
```

in development's `group_vars`, Ansible's default behavior **replaces the dictionary at the variable level**, causing the `server` and `features` branches to disappear. Never assume it deep-merges automatically.

### Approach 1 — Use Flat, Prefixed Variables

This is the approach used in the main example: `webapp_port`, `webapp_log_level`, and `webapp_metrics_enabled`. Each variable can be overridden independently, making it well suited for small or medium roles.

### Approach 2 — Use Two Separate Dictionaries and `combine`

When configuration has a complex structure, keep two differently named variables:

**`vars/webapp-common.yml`** (shared file placed alongside the `playbooks/` directory at the project root)

```yaml
---
webapp_base_config:
  server:
    port: 8080
  logging:
    level: info
    json: true
  features:
    metrics: true
    preview: false
```

**`inventories/development/group_vars/web/vars.yml`** (excerpt for this alternative model)

```yaml
---
webapp_environment_overrides:
  logging:
    level: debug
  features:
    preview: true
```

In the playbook, call `combine` explicitly:

```yaml
---
- name: Compute effective configuration from base and overrides
  hosts: web
  gather_facts: false

  vars_files:
    - ../vars/webapp-common.yml

  vars:
    webapp_effective_config: >-
      {{
        webapp_base_config
        | combine(webapp_environment_overrides | default({}), recursive=True)
      }}

  tasks:
    - name: Observe configuration after merging
      ansible.builtin.debug:
        var: webapp_effective_config
```

Expected logical result for development:

```yaml
webapp_effective_config:
  server:
    port: 8080
  logging:
    level: debug
    json: true
  features:
    metrics: true
    preview: true
```

**Note:** `vars/webapp-common.yml` and `webapp_environment_overrides` represent an **alternative structural pattern** compared to the role defaults in the main example. In real implementations, pick one variable contract and use it consistently in your roles/templates rather than accidentally maintaining two competing configuration mechanisms.

`combine(recursive=True)` merges nested dictionaries. For **lists**, the default policy is list replacement; if you want to append or handle lists specially, explicitly decide on `list_merge` and verify the output. Avoid enabling global merge settings expecting every variable to resolve as intended.

**Precedence note:** `vars_files` is a play-level variable source and can override inventory variables for colliding names. In the pattern above, `webapp_base_config` and `webapp_environment_overrides` have **two different names**, so we control merge order through the `combine` expression rather than relying on variable name collisions between two sources.

## 10. Separating Secrets by Environment with Ansible Vault

An environment-separation design is incomplete if `group_vars` files contain plaintext tokens, passwords, or private keys. Development secrets must differ from production secrets, and someone authorized to read dev configuration must not implicitly be allowed to read prod secrets.

You can add an encrypted file inside each environment's group vars directory:

```text
inventories/
├── development/
│   └── group_vars/
│       └── web/
│           ├── vars.yml
│           └── vault.yml       # Encrypted content
└── production/
    └── group_vars/
        └── web/
            ├── vars.yml
            └── vault.yml       # Encrypted content
```

`group_vars/web/` is a valid directory for variable files of the `web` group; Ansible reads YAML files inside it and decrypts the Vault file when supplied with the appropriate unlocking secret. Keep regular variables and sensitive variables in separate files, and avoid defining duplicate variable names across them.

Example of creating the development secret file:

```bash
ansible-vault create inventories/development/group_vars/web/vault.yml
```

In the editor opened by Vault, enter content such as:

```yaml
---
webapp_api_token: <token-provided-by-you>
```

The snippet above **illustrates the variable structure prior to encryption**. Never write real tokens into documentation, shell commands, logs, or messages. When saved properly, the file on disk must be in encrypted Vault format.

You can use `--vault-id` to separate decryption keys per environment and pass keys from a CI secret store. Example identifier:

```bash
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --check --vault-id dev@prompt
```

In automation, how Vault passwords are supplied depends on your secret management system and operational policy. Never commit Vault password files to Git and never pass passwords in plaintext command-line arguments.

If a configuration template contains secrets, consider setting `no_log: true` on the relevant task, applying strict target file permissions, and **never outputting diffs containing secrets to CI logs**. `no_log` helps limit disclosure in Ansible output, but cannot replace file permission management, artifact controls, or out-of-band runtime secret protection.

### Why Not Share One Secret Across Environments?

A token shared across both dev and prod creates an unnecessary security dependency. If the dev environment is compromised or a token needs rotation, production is affected as well. Using dedicated secrets and least-privilege accounts limits the blast radius of incidents.

## 11. Distinguishing Ansible Environment Concepts from OS Environment Variables

The term "environment" can refer to three different things:

| Concept | Examples | Purpose |
| --- | --- | --- |
| **Deployment environment** | Development / staging / production | Selects inventory, hosts, and value sets |
| **Ansible variable** | `webapp_port`, `webapp_public_url` | Drives tasks, templates, and roles |
| **OS environment variable** | `HTTP_PROXY`, `PATH`, `APP_MODE` | Supplies process or module environment |

In an Ansible task, the `environment` keyword passes operating system environment variables to the process executing a module or command:

```yaml
- name: Run check command with dedicated process environment
  ansible.builtin.command: /usr/bin/env
  environment:
    APP_MODE: staging
```

This example illustrates the concept; `APP_MODE: staging` does not select the staging inventory and does not turn into an Ansible variable named `APP_MODE` in every context. Do not confuse the `environment` keyword with the `group_vars` system.

In practice, select the inventory with `-i`, pass application configuration via Ansible/Jinja2 variables, and use `environment` only when a module or process requires OS environment variables.

## 12. Common Design Mistakes

| Symptom | Typical Cause | Remediation |
| --- | --- | --- |
| Having to fix the same task in three playbooks | Copying playbooks per environment | Move shared logic into a role; keep differences in inventory |
| Production connects to a development endpoint | Using dev value as default for a required endpoint | Remove bad default; require explicit declaration per environment and validate with `assert` |
| Inventory variable value does not take effect | Same-named variable in play vars, role vars, or `-e` has higher precedence | Trace variable source, inspect precedence levels, and remove unnecessary overrides |
| One host has a different value from peers in the same group | `host_vars` exists or host belongs to multiple competing groups | Inspect `ansible-inventory --host` and group hierarchy |
| Overriding one field wipes out other fields | Redefining the entire dictionary in `group_vars` | Use flat variables or two dictionaries with `combine(recursive=True)` |
| Playbook runs fine but affects the wrong hosts | Wrong inventory used or `hosts` pattern too broad | Require explicit `-i`, check `--list-hosts`, and use `--limit` |
| Secret file contents appear in logs or diffs | Plaintext secrets or sensitive templates printed | Use Vault/secret store, `no_log`, and safe logging practices |
| Staging passes but production fails | Different OS, permissions, packages, endpoints, or versions | Compare inventories and environment matrices; test on a small batch |
| Assuming `--check` is always exact | Modules vary in check mode support; runtime conditions exist | Combine syntax check, diff, staging runs, and controlled live rollout |

### Checklist Before Applying to Production

1. Verify the correct environment inventory file and expected host list with `--list-hosts`.
2. Verify required endpoints and settings do not default to dev values.
3. Check role paths, `become` permissions, collections/modules, and Ansible Core version.
4. Confirm secrets are supplied for the right environment; logs and diffs do not expose sensitive data.
5. Run `--syntax-check` and `--check --diff` within appropriate scope; account for check mode limitations.
6. Test in staging and target a small host group before rolling out broadly.
7. Have a plan to restore configuration files/services and verify post-run results.

On critical systems, these controls ensure that updates to shared configuration apply consistently while environment-specific data always has a clear origin.

## 13. Practice Exercises

**Exercise 1 — Separate Three Environments.** Using the structure in Section 2, create three inventories—development, staging, and production—each with a dedicated test host. Run `ansible-inventory --graph` to confirm the `web` group.

**Exercise 2 — Inherit Defaults.** Set `webapp_port: 8080` in role defaults. Override it to `8081` only in development. Explain why staging and production keep `8080`.

**Exercise 3 — Require Endpoint Declaration.** Remove `webapp_public_url` from staging `group_vars` and run validation against a lab host. Read the `assert` failure message, then restore a valid value.

**Exercise 4 — Verify Precedence.** Create `host_vars/dev-web-01.yml` with `webapp_port: 8090`; check the effective configuration. Then remove the host override so it falls back to `8081` from group vars.

**Exercise 5 — Merge Dictionaries.** Create `webapp_base_config` and `webapp_environment_overrides` as in Section 9. Change only `logging.level` and `features.preview`. Verify that `server.port` and `features.metrics` remain in the `combine` output.

**Exercise 6 — Environment-Specific Secrets.** Create two separate Vault files for development and staging using dummy secrets, use appropriate Vault IDs, and verify each file can be loaded without printing values to logs.

**Exercise 7 — Controlled Deployment.** Replace illustrative addresses with authorized lab hosts. Run `--syntax-check`, `--list-hosts`, and `--check --diff` before applying to a single host. Explain cases where check mode may not fully reflect live behavior.

### Self-Assessment Questions

1. Why is `role defaults` usually the right place for a role's default values?
2. When the same `web` group exists across three separate inventories, which machines does Ansible select?
3. What kinds of differences belong in `group_vars` vs. `host_vars`?
4. Why should you avoid supplying a development endpoint as a default for production?
5. When overriding a nested dictionary, why can un-redeclared fields disappear?
6. What variables does `ansible-inventory --host` show, and what is it not guaranteed to display?
7. What problem does Vault solve, and what additional measures are needed to prevent secret leaks through logs or artifacts?

## Key Takeaways

- **One shared role and one shared playbook** keep configuration logic maintained in a single place for multiple environments.
- **Inventory selects hosts; `group_vars`/`host_vars` define differences**; role defaults provide low-precedence baseline values.
- **Required environment-specific variables** such as URLs, clusters, or secrets should be validated explicitly before execution.
- **Variable precedence** determines the final value; nested dictionaries require an explicit `combine` mechanism if merging is desired.
- **Ansible Vault** protects secret data at rest on disk, but access control, logs, diffs, and runtime secrets still require protection.
- **`--list-hosts`, `--syntax-check`, `--check --diff`, `--limit`, and staging tests** reduce risk when the same automation code is promoted to production.
