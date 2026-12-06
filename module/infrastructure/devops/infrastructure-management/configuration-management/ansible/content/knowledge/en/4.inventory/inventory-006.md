# Organizing `group_vars` and `host_vars` in a Project Structure

In Ansible, the **inventory** answers the question *which machines are managed*, while variables define *how each group of machines or individual machine should be configured*. When a project has multiple web servers, database servers, and development/staging/production environments, putting all variables directly in the inventory or duplicating variables across every playbook quickly leads to duplication and errors.

The two directories **`group_vars/`** and **`host_vars/`** solve this problem: Ansible can automatically load variable files based on **group names** and **inventory host names**. This lesson walks through designing a maintainable structure, reading precedence order properly, separating variables by environment, and verifying effective configuration before applying changes.

This belongs to the **Inventory** chapter of the infrastructure configuration automation module with Ansible, laying the groundwork for playbooks, Jinja2, roles, collections, Vault, and consistent multi-machine configuration management.

## 1. Understanding the Roles of `group_vars` and `host_vars`

Suppose you have three web servers and two database servers. The web servers share the same service type and application port; one special web server needs a different port; and the entire environment shares an SSH account.

If you store all variables directly alongside each host, every change to a shared value requires editing multiple places. Classify variables by scope:

| Scope | Common location | Example variables | When to place there |
| --- | --- | --- | --- |
| Entire inventory | `group_vars/all.yml` or `group_vars/all/*.yml` | `environment_name`, `ansible_user` | Every host in that environment shares the value |
| A host group | `group_vars/web.yml`, `group_vars/database.yml` | `app_port`, `db_port` | Members of the same group need the same policy |
| A specific host | `host_vars/web-dev-01.yml` | Special `app_port`, individual `ansible_host` | Value truly differs for that exact host |
| Reusable role | `roles/web/defaults/main.yml` | Default `web_listen_port` | Role default value, allowing inventory to override per environment |

`group_vars` is a directory name with special meaning to Ansible, just like `host_vars`. File names or subdirectory names inside them must **match the group/host names recognized by Ansible**:

```text
[web]                  => group_vars/web.yml
web-dev-01             => host_vars/web-dev-01.yml
[database]             => group_vars/database.yml
default all group      => group_vars/all.yml
```

Do not confuse the **inventory name** with the connection IP. If the inventory declares `web-dev-01 ansible_host=192.0.2.11`, use `host_vars/web-dev-01.yml`, **not** `host_vars/192.0.2.11.yml`. The IP is the endpoint; `web-dev-01` is the host key in the inventory.

### 1.1. Automatic Loading Mechanism

Under the common default mechanism in `ansible-core`, the `host_group_vars` vars plugin locates variable files associated with groups/hosts. You **do not need** to write `vars_files:` in every play to load these standard files.

Common layouts:

```text
group_vars/
  all.yml
  web.yml
  database.yml

host_vars/
  web-dev-01.yml
  web-dev-02.yml
```

Or when a group has multiple files, use a directory with the same name as the group:

```text
group_vars/
  all/
    main.yml
  database/
    main.yml
    vault.yml

host_vars/
  web-dev-01/
    main.yml
```

Ansible can read valid variable files inside the corresponding subdirectory. Using `.yml` or `.yaml` extensions consistently improves readability and verification. When splitting a group into multiple files, avoid defining the same variable key in multiple files and relying on load order to determine the final value.

**Limitation to remember:** This automatic loading depends on vars plugin configuration. Heavily customized Ansible environments may alter this behavior; this lesson uses the standard `host_group_vars` mechanism of `ansible-core`.

## 2. Where to Place Variable Directories in a Project?

Ansible can look for `group_vars/` and `host_vars/` **relative to the inventory source** or **relative to the playbook directory** in supported cases. This placement determines which environment's variables get loaded.

### 2.1. Small Structure: One Inventory, One Playbook

```text
ansible-project/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
├── host_vars/
│   └── web-01.yml
└── site.yml
```

This layout fits labs or small projects with only one environment. Although easy to start with, it later becomes hard to isolate variables once `dev` and `prod` are introduced.

### 2.2. Recommended Structure: Separating by Environment

```text
ansible-project/
├── ansible.cfg
├── site.yml
├── roles/
│   └── web/
│       ├── defaults/
│       │   └── main.yml
│       └── tasks/
│           └── main.yml
└── inventories/
    ├── dev/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   ├── all/
    │   │   │   └── main.yml
    │   │   ├── web.yml
    │   │   └── database/
    │   │       ├── main.yml
    │   │       └── vault.yml
    │   └── host_vars/
    │       └── web-dev-01.yml
    └── prod/
        ├── hosts.yml
        ├── group_vars/
        │   ├── all/
        │   │   └── main.yml
        │   ├── web.yml
        │   └── database/
        │       ├── main.yml
        │       └── vault.yml
        └── host_vars/
            └── web-prod-01.yml
```

Each environment has its own inventory and its own variables. Group names (`web`, `database`) can stay identical between `dev` and `prod`, while variable values live in their respective directories:

- `inventories/dev/group_vars/all/main.yml` describes only the inventory-level defaults for `dev` when you select the `dev` inventory.
- `inventories/prod/group_vars/all/main.yml` describes the inventory-level defaults for `prod`.
- `inventories/dev/host_vars/web-dev-01.yml` holds exceptions specifically for host `web-dev-01`.
- `roles/web/defaults/main.yml` holds role defaults and can be shared across environments.

This approach lets the same `site.yml` playbook run against each inventory while receiving the corresponding environment values.

**Note on relative location:** For `ansible-playbook`, the vars plugin can also search for variable directories alongside the playbook. If you have both `group_vars/` at the project root and `inventories/prod/group_vars/`, you must clearly understand which source supplies which variable and their precedence. Beginners should place environment-specific variables **alongside the corresponding inventory** and avoid duplicating the same variable key for the same purpose across multiple locations.

Other commands such as `ansible-inventory` typically look relative to the inventory; when playbook-directory context is needed, you can pass `--playbook-dir`. Always specify `-i` explicitly to avoid accidentally using a different default inventory.

## 3. Complete Example: Inventories for `dev` and `prod`

Addresses in `192.0.2.0/24` in these examples are documentation addresses; they are **not** directly reachable endpoints. Replace them with valid lab IPs or DNS names before testing connectivity.

### 3.1. Declaring Hosts and Groups for `dev`

File `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.11
        web-dev-02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db-dev-01:
          ansible_host: 192.0.2.21
```

Under `hosts:`, `web-dev-01`, `web-dev-02`, and `db-dev-01` are **inventory names**. The `ansible_host` variable specifies the connection address for each machine. The `all` group is the special group containing every host in the inventory.

File `inventories/dev/group_vars/all/main.yml`:

```yaml
---
environment_name: dev
ansible_user: deploy
ansible_port: 22
app_port: 8080
```

These variables apply to all hosts in the `dev` inventory, unless overridden by a higher-precedence source. You can put shared values for connection, proxy, timeouts, or environment policy here; avoid placing variables meaningful to only one server type into `all` unnecessarily.

File `inventories/dev/group_vars/web.yml`:

```yaml
---
app_port: 8081
web_service_name: nginx
```

These values apply only to hosts in the `web` group. `app_port: 8081` overrides `app_port: 8080` from `all` for members of the `web` group.

File `inventories/dev/host_vars/web-dev-01.yml`:

```yaml
---
app_port: 8082
```

This is an exception specific to `web-dev-01`. There is no need to create a `host_vars` file for `web-dev-02` if that machine uses the group's values entirely.

File `inventories/dev/group_vars/database/main.yml`:

```yaml
---
db_port: 5432
```

Secrets for the `database` group will be placed separately in an encrypted `database/vault.yml`, not written directly in this example file. Vault is covered in section 7.

### 3.2. Declaring the Inventory for `prod`

File `inventories/prod/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.101
    database:
      hosts:
        db-prod-01:
          ansible_host: 192.0.2.201
```

File `inventories/prod/group_vars/all/main.yml`:

```yaml
---
environment_name: prod
ansible_user: deploy
ansible_port: 22
app_port: 8080
```

File `inventories/prod/group_vars/web.yml`:

```yaml
---
app_port: 9080
web_service_name: nginx
```

File `inventories/prod/host_vars/web-prod-01.yml`:

```yaml
---
app_port: 9081
```

File `inventories/prod/group_vars/database/main.yml`:

```yaml
---
db_port: 5432
```

Thus, the intentional configuration yields:

| Inventory host | Environment | Group | Effective `app_port` |
| --- | --- | --- | --- |
| `web-dev-01` | dev | web | `8082` from `host_vars` |
| `web-dev-02` | dev | web | `8081` from `group_vars/web.yml` |
| `web-prod-01` | prod | web | `9081` from `host_vars` |

In the example, database hosts still receive `app_port` from `all`, even though they do not use that variable. That indicates a design improvement opportunity: if `app_port` is only relevant to web servers, **move its default to `group_vars/web.yml`** and use `host_vars` only for exceptions. This lesson keeps it in `all` to illustrate multi-level overrides.

## 4. Which Variable Wins When Declared Multiple Times?

For **inventory variables with the same name** in a simple group/host hierarchy, Ansible merges from broader scope to more specific scope. Conceptually:

```text
group_vars/all
      |
      v
group_vars/<parent group>
      |
      v
group_vars/<child group>
      |
      v
host_vars/<host>
      |
      v
Effective inventory value for host
```

For example, `web-dev-01` resolves `app_port` as follows:

```text
group_vars/all/main.yml  -> app_port = 8080
group_vars/web.yml       -> app_port = 8081
host_vars/web-dev-01.yml -> app_port = 8082  (final value in inventory)
```

Within the same inventory variable structure, `host_vars` generally has higher precedence than `group_vars`. However, **overall Ansible variable precedence involves many more sources**. Variables from plays, tasks, roles, facts, CLI options, and especially `--extra-vars` have their own precedence rules; do not conclude that `host_vars` always beats every source. `--extra-vars` has very high precedence and normally overrides variables of the same name.

### 4.1. A Host Belonging to Multiple Groups

Suppose `web-dev-01` belongs to both `web` and `monitoring`, and both groups define `app_port`. For sibling groups, Ansible may merge them in alphabetical order by group name and provides the `ansible_group_priority` mechanism to adjust order when needed.

However, using the same variable name with two meanings across sibling groups often makes configuration hard to predict. Separate them by semantic scope, for example:

- `web_app_port` for the web service.
- `monitoring_exporter_port` for the monitoring exporter.

If you truly need to control merge order with `ansible_group_priority`, this variable must be defined **in the inventory source** while Ansible is processing groups; do not expect placing it inside `group_vars` to change group loading order as intended.

### 4.2. Parent Groups and Child Groups

Example inventory:

```yaml
---
all:
  children:
    application:
      children:
        web:
          hosts:
            web-dev-01:
              ansible_host: 192.0.2.11
```

Variables in `group_vars/application.yml` can be inherited by the child group `web`. If `group_vars/web.yml` declares the same key, the child group's variable takes precedence over the parent group during inventory merging.

### 4.3. When a Role Also Has Variables

For a role reusable across multiple environments:

```yaml
# roles/web/defaults/main.yml
---
web_listen_port: 8080
```

Then, the `prod` environment can override it:

```yaml
# inventories/prod/group_vars/web.yml
---
web_listen_port: 9080
```

The role still references `{{ web_listen_port }}`, while the environment-appropriate value comes from the inventory. This is why **`roles/<role>/defaults/main.yml`** is usually the right place for overridable defaults. `roles/<role>/vars/main.yml` has higher precedence than many inventory variables in typical contexts; placing environment-varying configuration there can make it difficult for operators to override.

### 4.4. Do Not Control Overrides by Chance

Inside `group_vars/database/`, you may have `main.yml` and `vault.yml`. Splitting files helps categorize variables by purpose, but do not create two files defining the same `db_port` and rely on file read order to determine the value. Keep **one clear source per value at each scope**, using host/group precedence intentionally.

## 5. `host_vars` Binds to Inventory Name, Not IP

Suppose the inventory contains:

```yaml
web:
  hosts:
    api-blue:
      ansible_host: 192.0.2.31
```

When using the snippet above inside a valid `all.children`, the inventory name is `api-blue`. The corresponding host vars file is:

```text
host_vars/api-blue.yml
```

Even if the IP changes:

```yaml
api-blue:
  ansible_host: 192.0.2.44
```

`host_vars/api-blue.yml` still applies to the same logical host. This is especially helpful when a VM is replaced or an endpoint moves to a different DNS name.

**Common mistake:** Creating `host_vars/192.0.2.31.yml` while the host is declared as `api-blue`. That file will not bind to `api-blue`, because Ansible looks up by **inventory name**, not by the contents of `ansible_host`.

Similarly, `group_vars/web.yml` applies only to the group named `web`. If the inventory renames the group to `webservers`, you must rename the file or reorganize groups and variables accordingly.

## 6. Reading Variables in Playbooks and Jinja2

The following `site.yml` file lets you observe the variables Ansible selects for each host without making configuration changes:

```yaml
---
- name: Display configuration from inventory
  hosts: all
  gather_facts: false

  tasks:
    - name: View host name, environment, and connection target
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          environment: "{{ environment_name }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"

    - name: View port for web group
      ansible.builtin.debug:
        msg: "Web app port for {{ inventory_hostname }} = {{ app_port }}"
      when: "'web' in group_names"
```

Relevant expressions:

| Expression | Result/meaning |
| --- | --- |
| `inventory_hostname` | Host name Ansible selected from the inventory, such as `web-dev-01` |
| `ansible_host \| default(inventory_hostname)` | Connection address if present, otherwise falls back to the inventory name |
| `group_names` | List of groups the current host belongs to, excluding the implicit `all` group |
| `app_port` | Merged value according to the active variable sources |
| `hostvars['web-dev-01']['app_port']` | Reads a variable of host `web-dev-01` by inventory name, when that host is in the loaded inventory |
| `groups['web']` | List of inventory names belonging to the `web` group |

With the `dev` inventory, the debug output is expected to show `web-dev-01` using `8082` and `web-dev-02` using `8081`. When run with the `prod` inventory, the same playbook reads the corresponding variables and `web-prod-01` has `app_port = 9081`.

### 6.1. Checking Which Hosts Will Be Selected

From the project root directory, run:

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-playbook -i inventories/dev/hosts.yml site.yml --list-hosts

ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml site.yml --list-hosts
```

`--graph` shows the group/host names loaded by the inventory; `--list-hosts` shows what the playbook's host pattern will select. Neither is an SSH test.

**Do not combine** `-i inventories/dev/hosts.yml` and `-i inventories/prod/hosts.yml` in the same command when the goal is to run an isolated environment: Ansible will merge multiple inventory sources, causing the playbook to select hosts from both `dev` and `prod` and mix identically named groups.

### 6.2. Checking Effective Variables for Each Host

```bash
ansible-inventory -i inventories/dev/hosts.yml --host web-dev-01
ansible-inventory -i inventories/dev/hosts.yml --host web-dev-02
ansible-inventory -i inventories/prod/hosts.yml --host web-prod-01
```

This is a useful tool to verify loading of `group_vars`/`host_vars`. The `--host` output reflects the inventory variables loaded by the command; it does not guarantee the final value of every variable at task runtime if the playbook or other precedence sources override them.

If Vault-encrypted files have been added, supply the right password or valid vault identity when running commands that require decryption, such as `--vault-id dev@prompt` or `--vault-id prod@prompt`.

**Security note:** `ansible-inventory --host`, `--list`, and `ansible.builtin.debug` can expose sensitive variable values in terminals, logs, or CI systems. Inspect and share only fields that do not contain secrets; never print passwords, tokens, or private keys.

### 6.3. Validating YAML and Controlled Execution

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml site.yml --limit web-dev-01
```

When `site.yml` consists only of `debug` tasks with `gather_facts: false`, printing variables does not require an SSH connection to target machines. To **test real connectivity**, use SSH or a module like `ansible.builtin.ping` against an appropriate environment, for example:

```bash
ansible -i inventories/dev/hosts.yml web-dev-01 -m ansible.builtin.ping
```

Ansible's ping command checks connectivity and module execution capability, typically requiring a suitable Python on Linux targets; it is not an ICMP ping. When moving to playbooks that modify configuration, run on a lab host first, inspect impact with `--check --diff` if supported by the modules, and only then roll out more broadly. Check mode cannot fully simulate every module.

## 7. Combining `group_vars` and `host_vars` with Ansible Vault

Inventories usually hold non-sensitive parameters such as service ports, feature flags, or data paths. Passwords, API tokens, and secret keys may be required for configuration, but **must never be stored in plaintext in YAML files committed to Git**.

A clean organization:

```text
inventories/
  prod/
    group_vars/
      database/
        main.yml
        vault.yml
```

The `database/main.yml` file can reference the secret value without containing it:

```yaml
---
db_port: 5432
db_application_password: "{{ vault_db_application_password }}"
```

Create a `vault.yml` file encrypted with Ansible Vault:

```bash
ansible-vault create --vault-id prod@prompt \
  inventories/prod/group_vars/database/vault.yml
```

The editor opened by Vault lets you enter the real `vault_db_application_password` variable; upon saving, the file is encrypted. The YAML syntax example below **only illustrates the content before encryption**, not plaintext to store in a repository:

```yaml
vault_db_application_password: "lab-secret-value"
```

When running a playbook that needs secret variables, provide the appropriate vault identity:

```bash
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --vault-id prod@prompt
```

Several key principles:

- Use names like `vault_db_application_password` to clearly distinguish variables stored encrypted from configuration variables consumed by roles.
- The encrypted `vault.yml` file can be tracked in Git according to organizational policy. The **Vault decryption password** must be managed separately and protected with proper access controls.
- Ansible Vault encrypts data **at rest**; after decrypting to run tasks, you must still control logs, output, and access permissions. Tasks handling secrets may need `no_log: true`.
- If the environment uses a centralized secret management system or a secret plugin, you can replace Vault file storage accordingly. There is no need to place all secrets into `host_vars` simply because they apply per machine.

Separating `main.yml` and `vault.yml` under the same group clarifies each file's role: one side holds public parameters, and the other holds encrypted sensitive data.

## 8. Design Conventions for Scalable Projects

### 8.1. Place Variables at the Narrowest Scope Without Duplication

Ask: “Is this value the same for **all hosts**, **one group**, or only **one host**?” If the entire web group uses `web_service_name: nginx`, put it in `group_vars/web.yml` instead of copying it into every `host_vars` file. Only if one machine has a different port should you create an exception in `host_vars`.

At the same time, do not overuse `host_vars` to store all application configuration. Having too many host exceptions often indicates poorly structured groups or playbooks embedding too much per-machine logic.

### 8.2. Use Semantic Variable Names

Use purpose-clear names such as `web_listen_port`, `db_port`, and `monitoring_exporter_port`. Avoid generic keys like `port`, `path`, or `name` when multiple roles run on the same host, as they can easily override one another unintentionally.

For roles or collections used in many places, adopt a consistent prefix for role variables, such as `web_` or `nginx_`. The goal is for readers to know which part of the system a variable affects without tracing the entire inventory.

### 8.3. Separate Environments and Keep Host Names Recognizable

Inventories can share group names like `web` or `database` so playbooks remain reusable. Host names should indicate the environment when inventories might be mixed or multi-environment logs inspected, such as `web-dev-01` and `web-prod-01`.

When using dynamic inventory from cloud or CMDB, group/host names may be generated by a plugin. Inspect the actual inventory output before creating `group_vars` or `host_vars` files; file names must match the exact generated names, not the "display name" in a management console if those two values differ.

### 8.4. Limit Where Environment Variables Live

Some teams place shared configuration in `group_vars` next to playbooks and environment-specific values in `inventories/prod/group_vars`. This can be valid, provided the team agrees on variable source conventions so the same key does not have two values that reduce readability.

Whenever you change directory structure, always re-verify with `ansible-inventory --host` and run a `debug` playbook in a lab environment. Do not assume Ansible automatically searches every file in every subdirectory of the project.

## 9. Real-World Errors and Diagnostics

| Symptom | Common cause | How to check / resolve |
| --- | --- | --- |
| Variable in `host_vars` does not appear | File named by IP instead of inventory name; or host name misspelled | Run `ansible-inventory --graph`; compare exact names in `hosts` with `host_vars/<host>.yml` |
| Group vars are ignored | File does not match group name, placed in wrong directory, or plugin did not load file | Inspect inventory structure, `--graph`, `--host`, and `group_vars` location |
| Group value is not as expected | Host also belongs to another group or has a `host_vars` override | Inspect the host's groups and search all definitions of the same key |
| Variable missing in `ansible-inventory` yet seen in playbook | Variables placed next to playbook directory rather than inventory | Check file location; use `--playbook-dir` if appropriate and supported |
| YAML syntax error | Bad indentation, tabs, colons `:`, or mismatched quotes | Inspect the specific file and run syntax/inventory checks with explicit `-i` |
| Vault variable fails decryption | Missing vault password/identity or wrong key used | Supply the right `--vault-id` for the environment; verify key management workflow |
| Command runs on both dev and prod | Passed multiple `-i` sources or used unexpected default inventory | Run `--list-hosts` before executing; limit to one environment as needed |
| `debug` playbook succeeds but SSH fails | `gather_facts: false` and `debug` only evaluate variables locally | Test actual SSH or `ansible.builtin.ping` to target hosts |
| Role config does not pick up group vars | Role has higher-precedence variables or another source overrides it | Check `roles/<role>/vars`, `defaults`, play vars, and extra vars |

**Short troubleshooting sequence:** first check **host/group names → file locations → merged variable values → higher-precedence variable sources → SSH connectivity → module execution**. This separates inventory loading issues from execution failures on target machines.

## 10. Self-Practice Exercise

Consider the following structure:

```text
inventories/lab/
├── hosts.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web-02.yml
```

Contents of `hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-01:
          ansible_host: 192.0.2.11
        web-02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db-01:
          ansible_host: 192.0.2.21
```

Contents of the variable files:

```yaml
# group_vars/all.yml
app_port: 8000
environment_name: lab

# group_vars/web.yml
app_port: 8080

# host_vars/web-02.yml
app_port: 8088
```

The three blocks above illustrate **the contents of three separate files**, not a single merged YAML file. Answer the following:

1. What is `app_port` for `web-01`?
2. What is `app_port` for `web-02`?
3. What is `app_port` for `db-01` in the current example?
4. If `web-02`'s `ansible_host` changes to `192.0.2.99`, is `host_vars/web-02.yml` still loaded?
5. If the inventory name `web-02` is changed to `web-second` without renaming the host vars file, what happens?
6. Which command should be run to verify `web-02`'s inventory values before attempting SSH?

**Answers:**

1. **`8080`**, because `group_vars/web.yml` overrides `all.yml`.
2. **`8088`**, because `host_vars/web-02.yml` overrides the variable from the `web` group.
3. **`8000`**, because only `all.yml` applies to host `db-01` for this key.
4. **Yes.** Host vars files are matched by the inventory name `web-02`, not by the connection IP.
5. `host_vars/web-02.yml` no longer matches host `web-second`; if no other variable source exists, the host receives `8080` from the `web` group.
6. Run `ansible-inventory -i inventories/lab/hosts.yml --host web-02` to inspect the effective inventory variables.

## 11. Checklist Before Using This Structure in a Real Project

- [ ] Each environment has a distinct inventory and is passed via `-i`.
- [ ] `group_vars/all` holds variables that truly apply environment-wide; service-specific variables live in appropriate groups.
- [ ] `group_vars/<group>` and `host_vars/<host>` names match exact group/host names in the inventory.
- [ ] `host_vars` stores only per-host exceptions, without duplicating all group variables.
- [ ] Role defaults use `defaults/main.yml` when meant to be overridden by inventory.
- [ ] No ambiguous duplicate variable keys exist across sibling groups.
- [ ] Passwords/tokens are managed via Vault or a secret manager per policy, never committed in plaintext.
- [ ] Checked `--graph`, `--host`, and `--list-hosts` to confirm hosts and variables before running configuration-changing playbooks.
- [ ] Tested in a lab environment / limited host set, checking changes and connection privileges before applying across many machines.

When **the inventory describes machines**, **`group_vars` describes shared policies**, **`host_vars` describes exceptions**, and **roles provide reusable logic**, you can operate many machines with the same playbook while preserving environment-specific configuration. This structure also creates a clear foundation for Jinja2, roles, Vault, and Ansible's change-verification workflow.
