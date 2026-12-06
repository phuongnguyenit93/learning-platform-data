# Creating Data with `set_fact` and Loading Files with `include_vars`

When automating infrastructure configuration with Ansible, you often need more than static variables declared in inventory. For example, the same playbook may deploy `dev` and `prod` environments, compute application addresses from hostnames, or combine shared defaults with per-environment exceptions. The **`ansible.builtin.set_fact`** and **`ansible.builtin.include_vars`** modules address these needs at playbook runtime.

- **`set_fact`**: creates or updates variables attached to each host from values and Jinja2 expressions at task execution time.
- **`include_vars`**: loads variables from YAML/JSON files or directories on the **control node** at task execution time; files can be selected dynamically based on conditions or environment variables.

This lesson belongs to the **Variables** chapter of the Ansible module covering inventory, connections, playbooks, modules, and Jinja2. The goal is to choose the right mechanism for creating and loading data so playbooks remain maintainable, avoid variable precedence conflicts, protect secrets with Vault, and validate behavior before deploying across multiple machines.

**After this lesson, you will be able to:** write `set_fact` and `include_vars` tasks with proper FQCN syntax; distinguish dynamic variables from pre-declared variables; choose file paths based on project layout; verify effective variables per host; understand host scope, precedence, and caching limits; and troubleshoot common errors.

## 1. Understanding Ansible Variables Before Using These Two Modules

Ansible has many variable sources. Not all sources are read at the same time or share the same precedence.

| Mechanism | Where Does Data Come From? | When Is It Appropriate? |
| --- | --- | --- |
| `group_vars/`, `host_vars/` | Variable files bound to inventory groups/hosts | Shared policies and per-host or per-environment exceptions |
| `vars:` | Variables declared in a play, block, or task | Values known when authoring the playbook, within that scope |
| `vars_files:` | List of variable files declared on a play | A predetermined set of variable files for a play, needing little task-level control |
| `ansible.builtin.include_vars` | File or directory selected when the task runs | Conditional loading, looped loading, or environment-driven selection |
| `ansible.builtin.set_fact` | Expressions and data computed at task runtime | Derived values, merged configurations, or storing processing state |
| `register` | Return value of a task | Reading `stdout`, `rc`, `changed`, or module return data |
| `--extra-vars` / `-e` | Parameters passed when invoking Ansible | Intentional input overrides; very high precedence |

For instance, when a `stat` task returns file info, you use **`register`** to capture that result; if you want to transform it into a boolean like `config_present`, you can use **`set_fact`**. If you want to bring dozens of environment parameters from YAML into a play, **`include_vars`** avoids repeating them inside tasks.

> Practical rule: use inventory or variable files for **stable configuration data**; use `include_vars` to control **when and from where data is loaded**; use `set_fact` for **values that truly need to be computed at runtime**.

## 2. Creating Data with `ansible.builtin.set_fact`

### 2.1. Basic Syntax

`set_fact` is a built-in module in `ansible-core`, invoked via FQCN `ansible.builtin.set_fact`:

```yaml
---
- name: Create variables while playbook runs
  hosts: all
  gather_facts: false

  tasks:
    - name: Create display name per host
      ansible.builtin.set_fact:
        display_name: "node-{{ inventory_hostname }}"

    - name: Print newly created variable
      ansible.builtin.debug:
        msg: "{{ display_name }}"
```

`inventory_hostname` is the host's name in the inventory. Each host gets its own `display_name`, such as `node-web01` and `node-web02`. A `set_fact` task **does not change the OS hostname**, create files on the target machine, or write configuration directly; it creates an Ansible variable in the execution context.

Typically, variables created by `set_fact` are used by **subsequent tasks** on the same host within that playbook run. The value is evaluated and assigned when the task executes, rather than acting as a live expression that automatically recalculates if source variables change later.

### 2.2. Computing with Jinja2

Suppose you have the following variables:

```yaml
vars:
  base_port: 8000
  port_offset: 81
  environment_name: dev
```

You can derive new data:

```yaml
- name: Compute values for later tasks
  ansible.builtin.set_fact:
    effective_port: "{{ (base_port | int) + (port_offset | int) }}"
    service_label: "{{ environment_name }}-{{ inventory_hostname }}"
```

After this task, `effective_port` represents the computed value `8081`; `service_label` carries the environment name and host. The `int` filter casts values before addition in case inputs arrive as strings (e.g., from CLI arguments).

If an input may be missing, use `default` **when a valid fallback truly exists**:

```yaml
- name: Use fallback port if no configured value exists
  ansible.builtin.set_fact:
    effective_port: "{{ app_port | default(8080) | int }}"
```

Do not use `default` to mask missing required variables. For required values, prefer `ansible.builtin.assert` to fail with a clear message.

### 2.3. Creating Dictionaries and Lists

`set_fact` can create structured data, not just strings:

```yaml
- name: Build logical configuration per host
  ansible.builtin.set_fact:
    runtime_config:
      host: "{{ inventory_hostname }}"
      service_name: demo-api
      listen_port: 8080
      log_enabled: true
      allowed_networks:
        - 10.0.0.0/8
        - 172.16.0.0/12
```

Accessing fields afterward:

```yaml
- name: Inspect port
  ansible.builtin.debug:
    msg: "{{ runtime_config.service_name }} listen={{ runtime_config.listen_port }}"

- name: Inspect allowed network list
  ansible.builtin.debug:
    var: runtime_config.allowed_networks
```

A named structure like `runtime_config` reduces the risk of colliding with overly generic variable names (`port`, `name`, `path`) when multiple roles run on the same host.

### 2.4. Merging Configuration with `combine`

Suppose you have default settings and environment-specific overrides:

```yaml
vars:
  default_config:
    server:
      port: 8080
      tls_enabled: false
    logging:
      level: INFO
  environment_overrides:
    server:
      port: 8443
```

If you want to **preserve** `server.tls_enabled` and override only `server.port`, you can use the Jinja2 `combine` filter with `recursive=True`:

```yaml
- name: Merge nested configuration structures
  ansible.builtin.set_fact:
    effective_config: >-
      {{ default_config | combine(environment_overrides, recursive=True) }}
```

Expected result:

```yaml
server:
  port: 8443
  tls_enabled: false
logging:
  level: INFO
```

This merge is **explicitly requested via the filter**. Do not confuse it with Ansible's variable precedence: when a higher-precedence source redefines a dictionary variable with the same name, you must not assume Ansible will deep-merge subkeys automatically.

### 2.5. How Does `set_fact` Differ from `register`?

Suppose you want to check whether a configuration file exists:

```yaml
- name: Check file
  ansible.builtin.stat:
    path: /etc/os-release
  register: os_release_result

- name: Convert result into a business variable
  ansible.builtin.set_fact:
    os_release_present: "{{ os_release_result.stat.exists | default(false) }}"

- name: Print processed value
  ansible.builtin.debug:
    var: os_release_present
```

`register` holds a **module result**, which may include `stat`, `changed`, `failed`, or other fields. `set_fact` creates **new variables that you name**. Both are host-scoped, but neither fully replaces the other's role.

The example above requires an eligible target host to run `stat`; the lab examples using only `set_fact` and `debug` in Section 5 can run on a local connection.

## 3. Loading Data with `ansible.builtin.include_vars`

### 3.1. Loading a Single YAML File

Suppose the project has `vars/app.yml`:

```yaml
---
app_name: demo-api
app_port: 8080
log_level: INFO
```

Using `include_vars`:

```yaml
- name: Load application variables from file
  ansible.builtin.include_vars:
    file: vars/app.yml

- name: Read loaded variables
  ansible.builtin.debug:
    msg: "{{ app_name }}:{{ app_port }}"
```

In this case, the keys in `vars/app.yml` (`app_name`, `app_port`, `log_level`) become variables that subsequent tasks can reference.

**Crucial point:** `include_vars` reads files from the Ansible execution environment (control node or execution environment) via Ansible's file lookup rules. It **does not SSH into the managed node to read files on the target host**. If you need to read file contents from a managed node, use an appropriate module such as `slurp` where suitable.

### 3.2. Using `name` to Keep Variables in a Namespace

When loading multiple files, common keys such as `port` or `name` can easily collide. The `name` parameter groups loaded keys into a single dictionary instead of placing them at the top level:

```yaml
- name: Load variables into a namespace
  ansible.builtin.include_vars:
    file: vars/app.yml
    name: app_config

- name: View application configuration
  ansible.builtin.debug:
    msg: "{{ app_config.app_name }}:{{ app_config.app_port }}"
```

Fields are now accessed as `app_config.app_name` and `app_config.app_port`. Loading with `name: app_config` **does not** create a top-level `app_port` variable.

This is a clean convention for large configurations: name dictionaries by purpose (`app_config`, `db_config`, `feature_config`) and access values beneath their respective dictionaries.

### 3.3. Dynamically Selecting Files by Environment

`include_vars` is a **task**, so it can use Jinja2 expressions, `when` conditionals, and loops just like other tasks.

```yaml
- name: Load file by environment
  ansible.builtin.include_vars:
    file: "vars/env/{{ target_env }}.yml"
    name: environment_config
```

With `target_env: dev`, the task loads `vars/env/dev.yml`; with `target_env: prod`, it loads `vars/env/prod.yml`.

If `target_env` comes from the CLI or an untrusted source, **validate against an allowlist** before using the variable to construct a file path:

```yaml
- name: Verify supported environment
  ansible.builtin.assert:
    that:
      - target_env in ['dev', 'prod']
    fail_msg: "Only dev or prod is supported"
```

Never build file paths directly from arbitrary input and load them unchecked; bad input can load the wrong file or cause the playbook to process unintended data.

### 3.4. Loading an Entire Directory

You can use the `dir` parameter instead of `file`:

```yaml
- name: Load feature configuration files
  ansible.builtin.include_vars:
    dir: vars/features
    extensions:
      - yml
      - yaml
    name: feature_config
```

Ansible reads matching files in the directory and merges variables according to `include_vars` rules. The module supports options such as `depth` (search depth), `files_matching` (filename filter), and `ignore_files` (files to skip); check the documentation for your installed version when needed.

**Do not define the same key across multiple files and rely on load order** to pick the final value. If multiple files contain `app_port`, separate scopes, rename keys, or define an explicit merge process. Directory loading may recurse into subdirectories by default; set `depth` explicitly when a directory has multiple levels.

### 3.5. Relative Paths Depend on Task Location

For an `include_vars` task written directly in a playbook, relative paths are normally resolved relative to the playbook directory. When the task lives inside a role, Ansible searches according to role structure, where the role's `vars/` directory is the standard location for `include_vars`.

Role example:

```text
roles/
  web/
    tasks/
      main.yml
    vars/
      tuning.yml
```

A task in `roles/web/tasks/main.yml` can write:

```yaml
- name: Load role variables
  ansible.builtin.include_vars:
    file: tuning.yml
    name: web_tuning
```

Ansible locates the file using role path resolution. Avoid guessing which file will load based on the **terminal's current working directory**; when path errors occur, check the task location, `file`/`dir` parameter, actual file placement, and role/playbook context.

### 3.6. How Do `include_vars` and `vars_files` Differ?

`vars_files` is a **play-level** keyword, whereas `include_vars` is a **task**:

```yaml
---
- name: vars_files example
  hosts: all
  vars_files:
    - vars/app.yml
  tasks:
    - name: Print application name
      ansible.builtin.debug:
        var: app_name
```

Compared to:

```yaml
---
- name: include_vars example
  hosts: all
  tasks:
    - name: Load variables when task runs
      ansible.builtin.include_vars:
        file: vars/app.yml
    - name: Print application name
      ansible.builtin.debug:
        var: app_name
```

Both approaches can yield the same values for simple setups, but their **timing and context** differ. `include_vars` is especially suited when you need conditional loading, looped loading of multiple files, or deciding a filename after an earlier task computes a variable.

## 4. Execution Timing and Variable Scope

### 4.1. Data Exists Only After the Task Creates or Loads It

Tasks execute in the order declared in the play. Example:

```yaml
tasks:
  - name: Create new variable
    ansible.builtin.set_fact:
      build_label: "release-{{ inventory_hostname }}"

  - name: Use newly created variable
    ansible.builtin.debug:
      var: build_label
```

If you reverse the order and reference `build_label` before the `set_fact` task, Ansible may report an undefined variable. Likewise, `include_vars` must execute before any task that consumes the variables that file provides.

A task **skipped by `when`** will not create or load variables as expected. When conditional branches exist, clarify whether the variable might be absent; use `assert` when the data is mandatory.

### 4.2. `set_fact` Is Scoped to the Current Host

Suppose the inventory contains `web01` and `web02`:

```yaml
- name: Create per-host label
  ansible.builtin.set_fact:
    host_label: "{{ inventory_hostname }}-ready"
```

`host_label` on `web01` is `web01-ready`, while on `web02` it is `web02-ready`. `set_fact` does not create a single shared global variable across all hosts.

Where appropriate, you can read another host's variable via `hostvars['web02']['host_label']`, **but only once that host has created the variable**. Do not rely on parallel execution order to read unready data from another host, especially when using `serial` or batching.

`include_vars` also runs in the context of each host being processed: the file is loaded into that host's variables. You can have different hosts load different files via conditions and per-host variables, but validate carefully so environment data does not get mixed up.

### 4.3. Do Variables Persist Across Separate Playbook Runs?

By default, variables created by `set_fact` exist for the **current Ansible execution** and remain available in subsequent plays of that same run for that host. They **do not automatically become configuration files on target hosts**, nor do they persist automatically into a brand-new `ansible-playbook` run.

If you need data reused across runs, consider **fact caching**, persistent data stores, or deliberately managed configuration files. The `cacheable` parameter is covered separately in Section 7.

## 5. End-to-End Practice: Loading `dev`/`prod` and Building Effective Config

This example is designed to **run on localhost** with a small inventory, requiring no external VMs or OS file modifications. You still use the exact playbook structure, FQCNs, and Jinja2 as when managing multiple Linux hosts over SSH.

### 5.1. Directory Structure

```text
ansible-variables-lab/
├── inventory.ini
├── site.yml
└── vars/
    ├── common.yml
    └── env/
        ├── dev.yml
        └── prod.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

`ansible_connection=local` tells Ansible to run tasks on the control node. In this lab, the tasks are `include_vars`, `set_fact`, `assert`, and `debug`, leaving OS state unchanged.

### 5.2. Declare the Shared Variable File

File `vars/common.yml`:

```yaml
---
service_name: demo-api
base_dir: /opt/demo-api
health_path: /health
```

These are **stable** application parameters. There is no need to duplicate them in each environment file.

### 5.3. Create `dev` and `prod` Data

File `vars/env/dev.yml`:

```yaml
---
environment_name: dev
app_port: 8081
replicas: 1
enable_debug: true
```

File `vars/env/prod.yml`:

```yaml
---
environment_name: prod
app_port: 9080
replicas: 3
enable_debug: false
```

Both files share the **same variable schema**, differing only in values. This lets the playbook construct `effective_config` using one formula rather than two nearly identical configuration branches.

### 5.4. Write `site.yml`

```yaml
---
- name: Build application configuration from variable files
  hosts: lab
  gather_facts: false

  vars:
    target_env: dev

  tasks:
    - name: Allow only valid environments
      ansible.builtin.assert:
        that:
          - target_env in ['dev', 'prod']
        fail_msg: "target_env must be dev or prod"

    - name: Load common variables
      ansible.builtin.include_vars:
        file: vars/common.yml
        name: common_config

    - name: Load variables for selected environment
      ansible.builtin.include_vars:
        file: "vars/env/{{ target_env }}.yml"
        name: env_config

    - name: Validate port range
      ansible.builtin.assert:
        that:
          - "(env_config.app_port | int) >= 1"
          - "(env_config.app_port | int) <= 65535"
        fail_msg: "app_port must be between 1 and 65535"

    - name: Build final configuration
      ansible.builtin.set_fact:
        effective_config:
          service: "{{ common_config.service_name }}"
          environment: "{{ env_config.environment_name }}"
          listen_port: "{{ env_config.app_port }}"
          replicas: "{{ env_config.replicas }}"
          debug: "{{ env_config.enable_debug }}"
          work_dir: "{{ common_config.base_dir }}"
          health_path: "{{ common_config.health_path }}"

    - name: Print effective configuration
      ansible.builtin.debug:
        var: effective_config
```

**Purpose of each task:**

1. `assert` rejects any `target_env` outside the allowlist before it is used to construct a file path.
2. `include_vars` loads `common.yml` into the `common_config` dictionary.
3. `include_vars` loads either `dev.yml` or `prod.yml` into `env_config`.
4. `assert` validates the port before the data is used for configuration deployment.
5. `set_fact` constructs the `effective_config` dictionary by combining data from both sources.
6. `debug` displays the active values to support pre-deployment inspection.

In this lab, **no task writes files or starts services on Linux**. Printing `effective_config` proves the data model loaded and computed properly, not that an application has been configured.

### 5.5. Check Syntax and Run

From `ansible-variables-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

With `target_env: dev`, the debug output **by value** is equivalent to:

```yaml
effective_config:
  service: demo-api
  environment: dev
  listen_port: 8081
  replicas: 1
  debug: true
  work_dir: /opt/demo-api
  health_path: /health
```

Formatting and how callbacks display numbers or booleans can vary across Ansible versions and settings; verify the **semantic values** rather than relying on exact line formatting.

Re-run for `prod` by overriding the input variable:

```bash
ansible-playbook -i inventory.ini site.yml -e 'target_env=prod'
```

You should expect `environment: prod`, `listen_port: 9080`, `replicas: 3`, and `debug: false`. Because `target_env` comes from extra vars, the CLI value overrides the play's `target_env: dev`.

Test invalid input to see `assert` fail early:

```bash
ansible-playbook -i inventory.ini site.yml -e 'target_env=unknown'
```

The environment validation task is expected to report **`FAILED`** with a clear message, and file-loading tasks do not run. This failure is intentional in the lab; do not create a `vars/env/unknown.yml` file.

### 5.6. Using the Result in Real Configuration Tasks

Once `effective_config` exists, a role can reference its fields like this:

```yaml
- name: Print expected endpoint
  ansible.builtin.debug:
    msg: >-
      http://127.0.0.1:{{ effective_config.listen_port }}{{ effective_config.health_path }}
```

In a real deployment project, you pass that data into appropriate modules such as `ansible.builtin.template`, `ansible.builtin.copy`, `ansible.builtin.package`, or service modules. Follow the workflow **validate data first → preview changes → roll out to limited hosts → verify**, rather than using `set_fact` as a substitute for state-managing modules.

## 6. Precedence: Do `include_vars` and `set_fact` Override Older Variables?

Within the same playbook, multiple sources can define the same key. Under typical precedence levels, variables loaded by **`include_vars` in a task** take precedence over many inventory and play variables; variables created at runtime by **`set_fact`** normally take precedence over `include_vars`; and **`--extra-vars`** has very high precedence.

Example:

```yaml
---
- name: Illustrate variable precedence
  hosts: lab
  gather_facts: false

  vars:
    app_port: 8000

  tasks:
    - name: Load file containing app_port 8081
      ansible.builtin.include_vars:
        file: vars/env/dev.yml

    - name: Set app_port 9000 at runtime
      ansible.builtin.set_fact:
        app_port: 9000

    - name: Print effective app_port
      ansible.builtin.debug:
        var: app_port
```

In this specific example, `debug` normally sees **`9000`** because `set_fact` set a higher-precedence value. If you run with `-e 'app_port=9999'`, the displayed value is typically **`9999`** because extra vars rank even higher.

However, **do not rely on repeatedly overriding the same variable name as a primary design pattern**. Putting source configurations in separate dictionaries (`app_config`, `env_config`) and explicitly building `effective_config` is cleaner, easier to review, and far less surprising.

### 6.1. Precedence Does Not Simply Mean "Last Task Wins"

A common misconception is that "whichever task runs last always wins." In reality, **variable precedence levels** and execution context determine the effective value. A later task cannot necessarily override a variable from a higher-precedence source, such as a value passed via `--extra-vars`.

Consult the variable precedence table for your specific Ansible version when resolving complex conflicts among role defaults, inventory vars, play vars, `include_vars`, `set_fact`, role parameters, and extra vars.

### 6.2. Dictionaries Can Be Replaced Wholesale

Suppose inventory contains:

```yaml
app_config:
  port: 8080
  logging:
    level: INFO
```

Then a higher-precedence source declares:

```yaml
app_config:
  port: 9080
```

Do not assume `app_config.logging.level` still exists because Ansible automatically merges dictionaries across sources. To merge nested structures, use **differently named** dictionaries and apply `combine(..., recursive=True)` intentionally.

## 7. `cacheable` in `set_fact` and Multi-Run Persistence Limits

`set_fact` supports the `cacheable: true` parameter:

```yaml
- name: Create a cacheable fact
  ansible.builtin.set_fact:
    discovered_role: "web"
    cacheable: true
```

This parameter **does not automatically enable a caching backend**. To persist data across separate `ansible-playbook` runs, you must also have a **configured and enabled fact cache plugin**. Without a persistent fact cache, do not expect `discovered_role` to survive after the process exits.

A subtle nuance: when using `cacheable: true`, Ansible creates two representations of the variable—a high-precedence **host variable** for the current run and a lower-precedence **`ansible_fact`** for fact caching. Consequently, a cached value restored in a later run may follow different precedence rules than the active `set_fact` variable in the current run.

`ansible.builtin.meta: clear_facts` clears the Ansible facts managed by that mechanism, **not necessarily the high-precedence host variable** just created by `set_fact` in the same run. Do not treat `clear_facts` as a way to "reset all runtime variables."

| Question | Default `set_fact` | `set_fact` with `cacheable: true` |
| --- | --- | --- |
| Usable in subsequent tasks on the same host? | Yes | Yes |
| Automatically creates a config file on the managed node? | No | No |
| Automatically persists to a new playbook run? | No | Only if an appropriate fact cache is configured and saved |
| Can encounter precedence surprises? | Yes | Yes; especially differences between host var and cached fact |

**Good design:** use `set_fact` for short-lived runtime computations; when long-lived state is needed, deliberately choose a persistent store, data lifecycle, and access controls. Do not cache secrets unless storage, encryption, and permissions have been thoroughly evaluated.

## 8. Security When Loading Files and Creating Variables

Both modules frequently handle **configuration data**, which may include passwords, tokens, or certificates. Loading or assigning a variable **does not automatically hide its data from all logs**.

### 8.1. Use Vault for Sensitive Data

Suppose a variable file contains an application password. Rather than storing plaintext in Git, encrypt the file with Ansible Vault:

```bash
ansible-vault create --vault-id dev@prompt vars/env/dev-secrets.yml
```

YAML content is entered in Vault's editor, and the file is stored encrypted on disk. When loading it with `include_vars`, supply the matching vault identity or decryption mechanism in the execution environment:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

This merely illustrates the Vault mechanism. The lab playbook in Section 5 **needs no secret file**, so there is no reason to create or load `dev-secrets.yml` to run that lab.

### 8.2. Do Not Print Sensitive Variables

On tasks that might display sensitive data, use `no_log: true` and avoid printing secrets with `debug`:

```yaml
- name: Load sensitive configuration
  ansible.builtin.include_vars:
    file: vars/env/dev-secrets.yml
    name: secret_config
  no_log: true
```

`no_log` helps reduce exposure in task output, but it **does not replace secret management**, operator access controls, fact cache protection, or external log governance.

Additionally, `--check --diff` does not guarantee hiding values inside configuration file contents. Do not distribute diffs or logs containing secrets.

### 8.3. Protect Dynamic File Paths

If `include_vars` derives a filename from a variable, constrain the variable to allowed values. Section 5 uses `assert` before loading `vars/env/{{ target_env }}.yml`.

In real projects, allowed environments (`dev`, `staging`, `prod`), repository permissions, and change review are often more important than merely trusting that an operator-supplied filename is valid.

## 9. Verifying Results and Troubleshooting Errors

### 9.1. Recommended Verification Commands

For the project structure in Section 5:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml -e 'target_env=dev'
ansible-playbook -i inventory.ini site.yml -e 'target_env=prod'
```

`--syntax-check` catches playbook syntax issues and many structural errors; with dynamic `include_vars`, files are selected when the task runs, so syntax and values across all branches are not necessarily checked by `--syntax-check` alone. Therefore, running each supported environment in a lab is essential.

A `debug` task showing `effective_config` validates output data. When using that data to configure Linux hosts, you must still verify connectivity, permissions, file/service state, and `--check --diff` behavior per module.

### 9.2. Common Error Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Could not find or access` file | Wrong `file`/`dir` path, environment name, or task location inside a role | Check actual path, playbook/role directory, and file-selection variable value |
| YAML parser error | Bad indentation, tabs, quotes, or structure inside variable file | Validate YAML in the loaded file for the failing run |
| `'app_config' is undefined` | Include task did not run, was skipped by `when`, or used a different namespace | Check task order, conditions, and `name:` on `include_vars` |
| `'dict object' has no attribute 'app_port'` | Loaded file lacks `app_port` key or changed structure | Inspect source file and validate with `assert` before use |
| Unexpected value | Overridden by a higher-precedence source, or `set_fact` reused the same name | Check `-e`, inventory sources, `include_vars`, `set_fact`, and key names |
| `target_env=unknown` fails at assert | Environment name is outside the allowed set | Choose `dev` or `prod`; update the allowlist via review when adding environments |
| Vault file fails to decrypt | Missing or mismatched vault identity or password | Provide the right `--vault-id` per policy and check Vault settings |
| Host cannot see another host's variable | The other host has not run `set_fact` yet or is excluded from inventory | Check host pattern, task ordering, and timing of `hostvars` lookup |
| Expected variable to persist across runs | Fact caching not enabled or variable was runtime-only | Configure fact cache if needed, or manage persistent state separately |
| `debug` leaks secret values | Printed an entire dictionary containing sensitive data | Do not debug secrets; use `no_log` where appropriate and separate public output |

### 9.3. Step-by-Step Investigation Flow

When `effective_config` is wrong, trace the issue in order:

```text
Hostname in inventory
        |
        v
Value of target_env / assert checks
        |
        v
File path selected by include_vars
        |
        v
Variable structure (name, keys, data types)
        |
        v
set_fact expressions and Jinja2 filters
        |
        v
Higher-precedence sources (e.g., -e)
        |
        v
Task consuming effective_config
```

Separate **variable data errors** from **connection or module errors on managed nodes**. A playbook may assemble `effective_config` cleanly on the control node and still fail when a role tries to write files or start services on target machines due to permissions or network issues.

## 10. Knowledge Check Exercises

### Exercise 1 — Compute Value After `set_fact`

Given:

```yaml
vars:
  base_port: 8000
  offset: 12

tasks:
  - name: Compute port
    ansible.builtin.set_fact:
      final_port: "{{ (base_port | int) + (offset | int) }}"

  - name: Print port
    ansible.builtin.debug:
      var: final_port
```

**Question:** What value does `final_port` hold, and when is it computed?

**Answer:** `8012`. `set_fact` evaluates and assigns the value when the task runs on that host, and subsequent tasks use the assigned value.

### Exercise 2 — Namespace with `include_vars`

File `vars/service.yml`:

```yaml
---
service_name: report-api
service_port: 8080
```

Task:

```yaml
- name: Load variables
  ansible.builtin.include_vars:
    file: vars/service.yml
    name: service_config
```

**Question:** Should subsequent tasks reference `service_port` or `service_config.service_port`?

**Answer:** `service_config.service_port`; the `name:` parameter groups the loaded keys under the `service_config` dictionary.

### Exercise 3 — Precedence Conflict

The play sets `app_port: 8000`. An `include_vars` task loads `app_port: 8081`. A `set_fact` task assigns `app_port: 9000`. The operator runs the playbook with `-e 'app_port=9999'`.

**Question:** What effective value does `app_port` have when a `debug` task reads it?

**Answer:** `9999`, because extra vars have very high precedence. Without `-e`, `set_fact` typically makes the effective value `9000` in this case.

### Exercise 4 — Load `dev` or `prod` File

You have `vars/env/dev.yml` and `vars/env/prod.yml`. Write tasks that allow selecting only those two environments and load the matching file under `runtime_env`.

**One solution:**

```yaml
- name: Validate environment
  ansible.builtin.assert:
    that:
      - target_env in ['dev', 'prod']

- name: Load environment variables
  ansible.builtin.include_vars:
    file: "vars/env/{{ target_env }}.yml"
    name: runtime_env
```

Afterward, you can read `runtime_env.environment_name` if the corresponding file declares the `environment_name` key.

### Exercise 5 — Cache Check

**Question:** If you add `cacheable: true` to a `set_fact` task without configuring a persistent fact cache, is a new playbook run guaranteed to read back the old value?

**Answer:** No. `cacheable: true` only marks data as eligible for caching in Ansible; an appropriately configured fact cache is required to persist data across runs.

### Exercise 6 — Choosing the Right Module

**Question:** You want to read an existing YAML file on a **managed node**. Should you use `ansible.builtin.include_vars` with `file:` pointing directly to a path on the managed node?

**Answer:** No. `include_vars` loads files from the control node/EE filesystem context. To fetch content from a managed node, use an appropriate module such as `slurp`, then decode and process the data as needed; handling sensitive data must be tightly controlled.

## 11. Pre-Production Project Checklist

- [ ] Stable source data lives in the right place (inventory, `group_vars`, `host_vars`, or variable files), not duplicated across tasks.
- [ ] `include_vars` uses `file` or `dir` properly with paths aligned to the playbook/role.
- [ ] When loading multiple files, prefer `name:` to keep data inside a meaningful dictionary.
- [ ] Dynamic filenames are validated with `assert` or strict selection rules.
- [ ] Tasks consuming variables run **after** the tasks that create/load them; skipped `include_vars` cases are accounted for.
- [ ] `set_fact` only builds necessary derived values, avoiding name collisions across too many variable sources.
- [ ] Data types and value ranges are checked for ports, paths, lists, environment names, or required business data.
- [ ] Precedence of `set_fact`, `include_vars`, and `--extra-vars`—including dictionary replacement—is understood.
- [ ] `set_fact` is not assumed to persist data; if `cacheable` is used, fact caching is properly designed and tested.
- [ ] Secret variables are protected with Vault/secret managers and never printed in `debug` or logs.
- [ ] Each environment has been tested with `ansible-playbook --syntax-check` and lab execution to verify dynamically loaded files.
- [ ] Before using data to modify systems, hosts are limited, `--check --diff` module support is reviewed, and post-apply state is verified.

**Takeaway:** `ansible.builtin.include_vars` controls **where and when data is loaded**, while `ansible.builtin.set_fact` controls **how new values are computed and attached to a host**. Combining them cleanly with inventory, Jinja2, roles, collections, and Vault lets you reuse one playbook across many machines and environments while keeping data sources, access control, and configuration outcomes predictable.
