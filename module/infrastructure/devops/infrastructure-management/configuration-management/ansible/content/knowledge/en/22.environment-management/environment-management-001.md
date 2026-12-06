# Organizing Separate Inventories for Development, Staging, and Production

## 1. Why Separate Inventories by Environment?

Ansible uses an **inventory** to know which hosts to connect to, which groups those hosts belong to, and which variables to use when running a playbook. In a system with three environments—**development**, **staging**, and **production**—the same set of configuration tasks typically needs to run with different host addresses, connection accounts, service settings, and levels of change control.

For example, a playbook that configures web servers can be shared across all three environments while applying:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| Purpose | Development, feature testing | Integration testing, pre-release validation | Serving real users |
| Target hosts | `dev-web-01` | `stg-web-01` | `prod-web-01`, `prod-web-02` |
| Example application port | `8080` | `8080` | `80` |
| Example log level | `DEBUG` | `INFO` | `WARNING` |
| Change scope | Can deploy to the entire test group | Deploy in small batches | Deploy host-by-host, with approval |

If you put all hosts into a single inventory and rely on manual conditions to distinguish them, just one command selecting the wrong group or one incorrect default variable can cause experimental changes to run on production. Separating inventories is how you **explicitly express environment boundaries** in the project structure, making auditing, access control, and CI/CD automation easier.

After this lesson, you will be able to:

- Design a separate inventory directory tree for each environment while sharing playbooks, roles, and collections.
- Split variables using `group_vars` and `host_vars` at the right scope, understanding how Ansible merges variables.
- Select an inventory explicitly with `-i` and verify the host set before execution.
- Organize secrets with Ansible Vault, segregate access permissions, and reduce the risk of accidentally running against production.
- Integrate this model into a consistent multi-host deployment workflow.

> **Scope:** This lesson uses static YAML inventories to demonstrate the principles. For continuously changing cloud infrastructure, `hosts.yml` can be replaced with dynamic inventory plugins, while still keeping data sources separated and verifying target hosts per environment.

## 2. Organizational Principle: Shared Logic, Environment-Specific Data

An Ansible project is organized as follows:

```text
ansible-infra/
├── ansible.cfg
├── playbooks/
│   └── site.yml
├── roles/
│   └── webserver/
│       ├── tasks/
│       │   └── main.yml
│       └── defaults/
│           └── main.yml
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   ├── all/
    │   │   │   ├── main.yml
    │   │   │   └── vault.yml       # optional, encrypted file
    │   │   └── web.yml
    │   └── host_vars/
    │       └── dev-web-01.yml
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           └── main.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── main.yml
                └── vault.yml       # optional, encrypted file
```

**Role of each component:**

| Component | Role |
|---|---|
| `inventories/development/hosts.yml` | Host and group list for development |
| `inventories/staging/hosts.yml` | Host and group list for staging |
| `inventories/production/hosts.yml` | Host and group list for production |
| `group_vars/all/main.yml` | Variables applied to every host in that environment's inventory |
| `group_vars/web.yml` | Variables used for the `web` group in the corresponding inventory |
| `host_vars/<hostname>.yml` | Variables specific to an individual host |
| `playbooks/site.yml` | Shared playbook, targeting hosts by group instead of hardcoding addresses |
| `roles/` | Packages configuration logic reused across multiple environments |

The `vault.yml` and `host_vars` files in the diagram are **optional**, created only when actually needed. In the sections below, we build each necessary file for illustration. The `group_vars/all/` directory allows holding multiple variable files for the `all` group, such as `main.yml` and an encrypted Vault file; there is no need to simultaneously create `group_vars/all.yml` in the same inventory.

An important principle is to **keep group names consistent**, such as `web`, `db`, and `app`, while hostnames, network addresses, and variable values change by environment. As a result, a playbook targeting `hosts: web` can apply to all three environments without modifying task code.

## 3. Writing Three Independent YAML Inventories

### 3.1. Development

```yaml
# inventories/development/hosts.yml
---
all:
  children:
    web:
      hosts:
        dev-web-01:
          ansible_host: 192.0.2.11
    db:
      hosts:
        dev-db-01:
          ansible_host: 192.0.2.21
```

### 3.2. Staging

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    web:
      hosts:
        stg-web-01:
          ansible_host: 198.51.100.11
    db:
      hosts:
        stg-db-01:
          ansible_host: 198.51.100.21
```

### 3.3. Production

```yaml
# inventories/production/hosts.yml
---
all:
  children:
    web:
      hosts:
        prod-web-01:
          ansible_host: 203.0.113.11
        prod-web-02:
          ansible_host: 203.0.113.12
    db:
      hosts:
        prod-db-01:
          ansible_host: 203.0.113.21
```

The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` belong to address blocks reserved for documentation examples; **they must be replaced with real addresses before connecting**. The aliases `dev-web-01`, `stg-web-01`, and `prod-web-01` are hostnames in the Ansible inventory (`inventory_hostname`); `ansible_host` specifies the actual connection address.

Key points to observe:

1. All three inventories have `web` and `db` groups, allowing shared playbooks to target the right machine roles.
2. **No production host appears in the development or staging inventory.** This is a boundary that must be protected through governance processes and automated checks.
3. Alias names have an environment prefix so operators can easily recognize them. If multiple inventory sources are accidentally combined, distinct aliases prevent information from two different machines from being merged into a host with the same name; however, **combining two inventories is still a dangerous operation** because the `web` group will then contain hosts from both environments.

## 4. Placing Environment Variables in `group_vars`

Most differences between development, staging, and production are **data**, not changes in how configuration is performed. Place those values in the `group_vars` directory next to the corresponding inventory:

```yaml
# inventories/development/group_vars/all/main.yml
---
environment_name: development
http_port: 8080
log_level: DEBUG
rollout_batch: "100%"
```

```yaml
# inventories/staging/group_vars/all/main.yml
---
environment_name: staging
http_port: 8080
log_level: INFO
rollout_batch: 2
```

```yaml
# inventories/production/group_vars/all/main.yml
---
environment_name: production
http_port: 80
log_level: WARNING
rollout_batch: 1
```

These are **illustrative** values, not mandatory standards. For example, real-world staging often needs configuration closer to production, and production typically uses a TLS port on a reverse proxy rather than running the application directly on port `80`.

The `rollout_batch` variable here is meaningful when passed to the play's `serial` attribute. The value `"100%"` allows running simultaneously across all hosts targeted in the play; integers `2` or `1` limit the number of hosts Ansible processes per batch. Actual concurrency is also affected by `forks`, strategy, and other settings.

### 4.1. Group-Specific Variables for `web`

Suppose only web servers need variables for web server workers:

```yaml
# inventories/development/group_vars/web.yml
---
web_worker_processes: 2
web_document_root: /srv/web
```

You can create a similar `group_vars/web.yml` file under staging and production with appropriate values. Ansible loads `group_vars/all/...` variables for all hosts in the active inventory, then loads variables for the groups each host belongs to.

### 4.2. Host-Specific Variables

```yaml
# inventories/development/host_vars/dev-web-01.yml
---
web_worker_processes: 1
```

On `dev-web-01`, the `web_worker_processes` value declared in `host_vars` takes precedence over the variable of the same name in `group_vars/web.yml` according to standard variable precedence rules. This is useful for host exceptions, though if every machine has too many exceptions, consistency will suffer.

**Practical rules:**

- Among standard variable sources of the same type, `group_vars/all` has lower precedence than `group_vars/web`, and `host_vars/dev-web-01` takes precedence over both.
- If a host belongs to multiple groups at the same level, the merge order may depend on group name order or `ansible_group_priority` configuration. When group relationships are complex, inspect the final value rather than guessing.
- Variables from plays, tasks, `set_fact`, and especially `--extra-vars` (`-e`) follow separate precedence rules; **`-e` has very high precedence** and can override values set in the inventory.
- Do not put sensitive information such as passwords, API tokens, or private keys in plaintext `group_vars`.

### 4.3. Where Does Ansible Load `group_vars` From?

The `host_group_vars` plugin looks for variables in `group_vars/` and `host_vars/` relative to the **inventory source**, and in certain situations also checks the playbook directory. With this illustrative invocation:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml
```

Ansible can read `inventories/staging/group_vars/all/main.yml`, and when switching to `-i inventories/production/hosts.yml`, it reads the corresponding data in `inventories/production/group_vars/`. To avoid variable loading order conflicts, this project pattern **does not create** shared `group_vars/all.yml` files next to the `playbooks/` directory using the same environment variable names. Values that are truly shared across all environments should be moved into **role defaults** or an intentionally designed shared configuration layer.

## 5. One Shared Playbook for All Three Inventories

Create a self-contained playbook to verify the selected configuration before introducing system-modifying tasks. The following `assert` and `debug` tasks do not require an external role:

```yaml
# playbooks/site.yml
---
- name: Verify web server group configuration
  hosts: web
  gather_facts: false
  serial: "{{ rollout_batch | default('100%') }}"

  tasks:
    - name: Ensure environment variables are valid
      ansible.builtin.assert:
        that:
          - environment_name is defined
          - environment_name in ['development', 'staging', 'production']
          - http_port is defined
          - http_port | int >= 1
          - http_port | int <= 65535
        fail_msg: "Missing environment variable or invalid configured port"

    - name: Display expected scope of impact
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} belongs to {{ environment_name }},
          will use port {{ http_port }} and log level {{ log_level }}
```

When run against development, the playbook uses the development `web` group and variables under `inventories/development/`. When run against production, the same playbook selects `prod-web-01` and `prod-web-02`, reads production variables, and limits `serial` to one host at a time.

Run from the root directory `ansible-infra/`:

```bash
# Check development configuration
ansible-playbook -i inventories/development/hosts.yml playbooks/site.yml

# Check staging configuration
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml

# Check production configuration, after verifying hosts and obtaining proper authorization
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml
```

The sample playbook only validates variables and displays information, so it **does not perform actual configuration**. When moving to deployment, replace or add real tasks such as `ansible.builtin.template`, `ansible.builtin.package`, or calling the `webserver` role; keep configuration logic in roles and place environment-specific values in the inventory. Before any real change, run syntax checks, check mode, and target host verification as described in the following sections.

## 6. Inspecting the Inventory Before Running Any Changes

**Reading an inventory does not execute configuration on hosts.** Ansible provides host-list inspection tools so operators know exactly which environment they are targeting.

```bash
# View group structure and hostnames for each environment
ansible-inventory -i inventories/development/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph

# View only the host list the playbook will target
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml --list-hosts

# Check syntax
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml --syntax-check
```

For the production example, `--list-hosts` must show **the two production web hosts**. If the list differs from expectations, you must inspect and fix the inventory or playbook before proceeding. `ansible-inventory --list` and `--host <alias>` also help diagnose effective variables, though they may display sensitive data; avoid printing full output to CI logs or public channels.

### Use `--limit` to Narrow Scope, Not to Select an Environment

```bash
# Run on a single production host (still must explicitly specify the production inventory)
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit prod-web-01
```

`--limit` only **filters** hosts already present in the inventory; it does not decide which inventory is loaded. A command with `--limit web` can still affect production by mistake if `-i` points to production. To protect environments, always choose the right `-i` first and then use `--limit` to target a subset of hosts.

**Do not mix multiple environment inventories in a single run** without a very clear plan:

```bash
# WARNING: the web group will contain machines from both development and production!
ansible-inventory \
  -i inventories/development/hosts.yml \
  -i inventories/production/hosts.yml \
  --graph
```

Ansible can combine data from multiple `-i` sources; groups with the same name will be merged. That is why **separating files** must go hand in hand with **specifying only one environment** in scripts or pipelines.

## 7. Configuring `ansible.cfg` to Avoid Defaulting to the Wrong Environment

Ansible can pick up a default inventory from `ansible.cfg` or `ANSIBLE_INVENTORY` if `-i` is omitted. For systems that include production, a straightforward operational practice is to **never default `inventory` to production**, and always pass an explicit inventory path in every command or CI job.

```ini
# ansible.cfg placed at the project root directory
[defaults]
roles_path = ./roles
host_key_checking = True
```

The example above configures the roles path and enables SSH host key verification; it does not declare `inventory`, forcing the deployment commands in this documentation to explicitly specify an inventory with `-i`. Note that Ansible still has default inventory mechanisms depending on machine configuration; therefore, omitting the `inventory` line should not be treated as an absolute technical guardrail. Enforce rules or deployment scripts that validate `-i` and an allowed environment.

You can verify the effective configuration with:

```bash
ansible --version
ansible-config dump --only-changed
```

Ansible searches for configuration files in precedence order such as `ANSIBLE_CONFIG`, `ansible.cfg` in the current directory, `~/.ansible.cfg`, and `/etc/ansible/ansible.cfg`. Environment variables and command-line options can also alter behavior. Consequently, running commands in a different directory or on a different CI runner may pick up a different config file. Ensure the execution environment has a deterministic working directory and verify which config file is in use.

## 8. Protecting Secrets and Separating Access Permissions Between Environments

Separating inventories does not automatically separate **access permissions**. A staff member allowed to modify development does not necessarily need SSH access to production, permission to read production secrets, or permission to trigger production jobs.

### 8.1. Each Environment Has an Appropriate Credential Source

- **Development:** SSH accounts, keys, and secrets used for the test environment.
- **Staging:** Staging accounts and secrets, which may resemble production in configuration but do not share production passwords.
- **Production:** Operational accounts granted via IAM/RBAC, SSH keys, secret managers, or tightly controlled CI credentials; real changes should require an approval step.

Regular variables such as `http_port` can stay plaintext in `group_vars/all/main.yml`, whereas passwords, tokens, and private keys must use appropriate protection mechanisms. With Ansible Vault, you can create a dedicated encrypted variable file directly inside the production inventory:

```bash
# Open an editor to create an encrypted secrets file for production
ansible-vault create \
  --vault-id production@prompt \
  inventories/production/group_vars/all/vault.yml
```

In the editor opened by Vault, enter YAML such as `database_password: ...` with the **actual secret value**, then save so Ansible encrypts the file. `vault.yml` will sit alongside `main.yml` in `group_vars/all/` and can be loaded by Ansible as variables for the `all` group. Never store the Vault password in the repository or in plaintext command-line arguments. Avoid saving plaintext secrets first and encrypting them only later if the environment risks automatic syncing or committing.

When running a playbook that needs to read that Vault file, supply an authorized decryption method:

```bash
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --vault-id production@prompt \
  --list-hosts
```

This illustrates how to specify a vault ID; in CI you can use `--vault-id production@<secure-password-source>` or a secret manager plugin instead of an interactive prompt. **A vault ID name does not replace access control**, and Ansible Vault primarily protects data *at rest on disk*; you must also control who is allowed to decrypt and whether secrets appear in logs. For tasks using sensitive data, consider `no_log: true` and exercise caution when using `--diff`.

### 8.2. Prevent Unintended Overrides of Environment Variables

A command such as:

```bash
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  -e environment_name=development
```

**Does not** switch the command's target hosts to development. It only overrides the `environment_name` variable, while `-i` still contains production hosts. This is an important pitfall because `-e` variables have high precedence. In pipelines, the input environment name must be used to **select the right inventory file**; never assume that setting an `environment_name` variable is enough to select the environment.

## 9. Integrating into CI/CD and Preventing Accidental Production Deployments

A good pipeline needs a single, validated source for environment selection. In a Linux shell, the following snippet illustrates allowing only three values:

```bash
#!/usr/bin/env bash
set -euo pipefail

# TARGET_ENV supplied by the operator or CI job
TARGET_ENV="${TARGET_ENV:?Must select TARGET_ENV}"

case "$TARGET_ENV" in
  development|staging|production) ;;
  *)
    echo "Invalid environment: $TARGET_ENV" >&2
    exit 2
    ;;
esac

INVENTORY="inventories/${TARGET_ENV}/hosts.yml"

# Read-only checks before allowing real changes to run
ansible-inventory -i "$INVENTORY" --graph
ansible-playbook -i "$INVENTORY" playbooks/site.yml --list-hosts
ansible-playbook -i "$INVENTORY" playbooks/site.yml --syntax-check

# The actual deployment job requires an approval step and matching credentials,
# especially when TARGET_ENV=production.
```

This script validates the input environment and performs only read/verification steps. In a complete pipeline, follow this with testing, deployment, and monitoring steps. To protect production, **configure permissions and approvals on the CI/CD platform itself**: protected environments/jobs, credentials accessible only to production jobs, branch/tag release restrictions, and audit logs. A string comparison in shell is not enough to protect production if the runner or caller can arbitrarily attach production credentials.

Typical workflow:

```mermaid
flowchart TD
    A[Select development, staging, or production] --> B[Validate environment name]
    B --> C[Select exactly one inventory file]
    C --> D[Check inventory graph and list-hosts]
    D --> E[Syntax check and appropriate tests]
    E --> F{Is it production?}
    F -->|No| G[Deploy using environment credentials]
    F -->|Yes| H[Approve and provide production credentials]
    H --> I[Deploy in small batches]
    G --> J[Verify results]
    I --> J
```

Once real roles are in use, you can preview expected changes with `--check --diff`, then deploy with an appropriate `serial`:

```bash
# Example: check production without automatically applying changes
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --check --diff --limit prod-web-01
```

`--check` is a dry-run prediction mode whose behavior depends on each module's level of support and does not guarantee exact simulation of every change. `--diff` can print configuration file contents including sensitive data; use it only after assessing the risk of exposing secrets in output. The sample playbook in this lesson only contains `assert` and `debug`, so check mode will make no real changes; with real deployment roles, you must test in the corresponding environment.

## 10. When to Use Dynamic Inventory?

Static inventories are suitable when the host count is relatively stable. If servers are continuously created and destroyed in the cloud, use an **inventory plugin** from the cloud provider or infrastructure management system to read hosts dynamically. However, separating environments remains a requirement to uphold:

```text
inventories/
├── development/
│   ├── cloud.yml       # inventory plugin with development filters
│   └── group_vars/
├── staging/
│   ├── cloud.yml       # inventory plugin with staging filters
│   └── group_vars/
└── production/
    ├── cloud.yml       # inventory plugin with production filters
    └── group_vars/
```

For example, an inventory plugin configuration can filter by tag `Environment=production`, cloud account, project ID, or dedicated subscription. When hosts are generated dynamically, there should be **multiple layers of constraints**: filter by account/project as well as by tag, rather than trusting arbitrary user-applied tags alone. Verify with `ansible-inventory -i inventories/production/cloud.yml --graph` before using the plugin in a playbook. Plugin syntax varies by provider/collection; read the specific plugin documentation and provision credentials that only have access to the corresponding environment.

The goal remains: **shared playbooks and roles, separate inventories and secrets, and verified deployment scope**.

## 11. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Running development shows production hosts | Wrong `-i` passed or multiple inventory sources accidentally combined | Inspect the command, use only one inventory file, run `--graph` and `--list-hosts` |
| `hosts: web` finds no machines | Inventory lacks `web` group, group name differs, or wrong inventory file | Check YAML and `ansible-inventory --graph`; standardize group names across environments |
| Production parameter has development value | `group_vars` placed in wrong directory, overridden by `-e`, or wrong inventory used | Verify variable paths, precedence order, and effective variables; avoid overusing `-e` |
| Host has different configuration from peers in the same group | `host_vars` overrides `group_vars` or host belongs to additional groups | Inspect variable files and final host values safely |
| Ansible prompts for Vault password when only running `--list-hosts` | Inventory or related vars contain an encrypted Vault file | Supply a valid vault secret in an authorized environment; never put passwords in logs |
| SSH connects to wrong host or cannot connect | Alias and `ansible_host` mismatch, wrong environment credentials, or network blocked | Check addresses, SSH host keys, connection account, routing/firewall, and environment secrets |
| Only a few hosts are configured | `--limit`, `serial`, `when` condition, or host missing from group | Check `--list-hosts`, batch variable values, and per-batch results |
| Pipeline can auto-run production without approval | Production credentials and CI permissions are not segregated | Enforce job/environment permissions, approvals, branch policies, and auditing |

## 12. Hands-On Exercises

### Exercise 1 — Create Three Inventories

Create the exact directory tree `inventories/development`, `inventories/staging`, and `inventories/production`. Copy the YAML files from Section 3 and replace the example addresses with an authorized lab environment. Run:

```bash
ansible-inventory -i inventories/development/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

**Expected outcome:** The same `web` group appears in all three checks, but each time it contains only hosts belonging to the selected environment.

### Exercise 2 — Reuse the Playbook, Swap Variables

Create `group_vars/all/main.yml` for each environment per Section 4; use `playbooks/site.yml` from Section 5. Run the playbook against development and then staging, observing the hostname, `environment_name`, `http_port`, and `log_level`. Explain why the playbook does not need modification when switching environments.

### Exercise 3 — Verify Variable Precedence

Create `inventories/development/group_vars/web.yml` declaring `web_worker_processes: 2`, then create `inventories/development/host_vars/dev-web-01.yml` with `web_worker_processes: 1`. Add a temporary `debug` task to inspect the variable (do not use this for secrets). Predict the effective value on `dev-web-01`, confirm by running a test, and remove the temporary debug task if no longer needed.

### Exercise 4 — Spot the Dangerous Command

Consider two commands:

```bash
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  --limit web -e environment_name=development

ansible-playbook -i inventories/development/hosts.yml playbooks/site.yml \
  --limit dev-web-01
```

**Question:** Which environment does the first command actually target? Why is `-e environment_name=development` not safe enough? How do you inspect the host list before running?

**Answer:** The first command still targets **production**, because the host source is selected by `-i`; `-e` only changes the variable value. The second command targets one development host. Use `ansible-inventory --graph` and `ansible-playbook ... --list-hosts`, while enforcing real permission and approval controls for production.

## 13. Key Takeaways for Multi-Environment Infrastructure Design

- **Reuse logic:** One playbook or role can serve multiple environments when host groups and input variables are named consistently.
- **Separate data:** Each environment owns its own `hosts.yml`, `group_vars`, `host_vars`, and secrets; never use production details as defaults for development.
- **Select hosts explicitly:** Always pass `-i` identifying a single environment and verify `--list-hosts`; `--limit` only narrows an already selected host set.
- **Control permissions:** Inventory only describes scope; IAM, separate credentials, and CI approvals are what actually protect production.
- **Verify changes:** Run syntax checks, appropriate tests, check mode, and batched rollouts before applying broadly.

## Official References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): inventory syntax, groups, hosts, variables, and multiple inventory sources.
- [Ansible — Organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#organizing-host-and-group-variables): how to organize `group_vars` and `host_vars`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable precedence and scoping.
- [Ansible — Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): protecting sensitive data.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugins and dynamic host sources.
- [Ansible — ansible-inventory command](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): inventory inspection commands.
