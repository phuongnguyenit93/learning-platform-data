# Handling Undefined Variables, Conditional Expressions, and Template Errors in Ansible

## 1. Why Are Variable and Jinja2 Errors Hard to Diagnose?

In Ansible infrastructure configuration management, **inventory** defines hosts and environment variables; **playbooks/roles** use those variables to select tasks and declare desired state; and **Jinja2** turns data into module parameters or file contents. A misspelled variable name, an unexpected data type, or a poorly written conditional expression can cause tasks to be skipped, send broken configs to many hosts, or fail the playbook before it even connects.

For instance, in inventory an operator declares `app_enabled: "false"` (a string), yet the playbook evaluates a conditional without type conversion. A task may run unexpectedly. Or a template references `database['password']` when the variable actually declared is `db_credentials`, causing Ansible to report an undefined variable and skip creating the file. Similar errors surface when roles are reused across staging, production, and hosts with differing variable shapes.

This lesson belongs to the **Diagnostics** chapter in the Ansible track; its objectives are:

- Read `'variable' is undefined` messages accurately and trace the **expected variable source**.
- Distinguish **undefined**, `null`, empty strings, `0`, `false`, and missing dictionary keys.
- Use `is defined`, `is undefined`, `default`, `mandatory`, `omit`, and `assert` to separate optional and required inputs.
- Write safe `when`, `failed_when`, and `changed_when` conditionals, distinguishing strings from booleans and numbers.
- Diagnose YAML syntax errors, template rendering failures, type mismatches, missing template paths, and `validate` errors.
- Use `ansible-inventory`, `ansible-doc`, `debug`, `type_debug`, `--syntax-check`, and `--check --diff` without leaking secrets.
- Build a `localhost` lab to reproduce, explain, and fix errors.

Examples assume a Linux controller with `ansible-core`, Python 3, and permission to create files under `/tmp`. No cloud connections or production changes are needed.

## 2. Read Errors by Layer: Parser, Variable, Conditional, or Module

When Ansible reports a task failure, the first step is identifying **which layer failed**, because each layer calls for a different check.

| Symptom | Possible Failing Layer | Example | First Verification Step |
| --- | --- | --- | --- |
| `Syntax Error while loading YAML` | YAML parser | Omitting quotes around `{{ app_path }}` at start of YAML value. | `ansible-playbook --syntax-check`, inspect line and indentation. |
| `'app_port' is undefined` | Variable / Jinja rendering | Template references a variable absent from host scope. | `debug: var`, inventory hostvars, role defaults/vars. |
| `dict object has no attribute 'port'` | Nested data | `app_config.port` where dictionary lacks key `port`. | `debug: var=app_config` (only if no secrets), `is defined`. |
| `The conditional check ... failed` | Conditional expression | Wrong operator, wrong type, or non-existent variable. | Split condition and test with `debug: var` or `assert`. |
| Task reported `skipping` | `when` evaluated false / scope | Input is `"false"` without proper type coercion. | Check value and type, `--list-hosts`, tags. |
| `template error while templating string` | Jinja syntax/filter/test | Mismatched `{% if %}` tags or unknown filter. | Read `.j2` file and inspect the reported template snippet. |
| `Could not find or access '...j2'` | Source path on controller | Wrong `src` or template not inside role. | Check role layout and `src` path. |
| `validation failed` | Rendered-content validator | Temp file created, yet `validate` reports invalid JSON/Nginx config. | Inspect intended output in lab and validation command. |
| `Permission denied` | Host/remote file/module | User lacks permission to write `dest`. | Check owner/mode and `become`; do not blindly tweak variables. |
| `UNREACHABLE` | SSH/WinRM connectivity | Wrong host, key, port, or firewall. | Check inventory connection, network, and auth before Jinja. |

A template error can occur while Ansible evaluates parameters **on the controller**, before sending any module to the target host. Never assume every error carrying a task name originated on the target machine.

```mermaid
flowchart TD
    A["Playbook fails or task skips unexpectedly"] --> B{"Can YAML parse?"}
    B -->|"No"| C["Fix YAML, quotes, and indentation"]
    B -->|"Yes"| D{"Are host/inventory and variables right?"}
    D -->|"No"| E["Check scope, precedence, defined/default"]
    D -->|"Yes"| F{"Are when / failed_when types right?"}
    F -->|"No"| G["Convert types, split conditions, debug safely"]
    F -->|"Yes"| H{"Does Jinja render cleanly?"}
    H -->|"No"| I["Fix expression/filter/template path"]
    H -->|"Yes"| J{"Do module/validate/target succeed?"}
    J -->|"No"| K["Check permissions, dependencies, file content"]
    J -->|"Yes"| L["Assert postconditions and idempotency"]
```

**Diagnostic rule:** fix errors at **inputs and logic** before escalating privileges, disabling validation, or ignoring failures. A careless `default` can make a playbook pass "green" while misconfiguring production.

## 3. Undefined Differs from Null, Empty, False, and Zero

An **undefined** variable means Ansible/Jinja could not find the requested variable or attribute name in scope. It is **not** equivalent to a variable that exists and holds `null`, `""`, `false`, `0`, `[]`, or `{}`.

```yaml
---
vars:
  app_name: ""         # Defined, empty string
  app_enabled: false    # Defined, boolean false
  app_count: 0         # Defined, integer 0
  app_options: {}      # Defined, empty dictionary
  optional_value: null # Defined, None/null value
  # app_port is undeclared: undefined
```

Using Jinja2 tests:

```yaml
- name: Distinguish variable states
  ansible.builtin.debug:
    msg:
      - "app_name defined={{ app_name is defined }}"
      - "app_name length={{ app_name | length }}"
      - "app_enabled false={{ app_enabled is false }}"
      - "app_count zero={{ app_count == 0 }}"
      - "optional_value none={{ optional_value is none }}"
      - "app_port undefined={{ app_port is undefined }}"
```

Decision table:

| Actual Value | `is defined` | `is none` | `default('x')` | `default('x', true)` |
| --- | --- | --- | --- | --- |
| Does not exist | false | Do not access directly unguarded | `x` | `x` |
| `null` | true | true | Keeps `None` | `x` |
| `""` | true | false | Keeps `""` | `x` |
| `false` | true | false | Keeps `false` | `x` |
| `0` | true | false | Keeps `0` | `x` |
| `[]` or `{}` | true | false | Keeps empty list/dict | `x` |
| `"hello"` | true | false | Keeps `hello` | Keeps `hello` |

The second parameter to `default`, shown as `true`, applies the fallback even when the variable is defined yet *falsey*. Do not enable it mechanically: `0` can be a valid numeric value, and `false` often signals disabling a feature.

## 4. Finding Where a Variable Should Be Declared

`'service_port' is undefined` only tells you **the value is missing where it was referenced**. It does not explain why it is missing. A variable can come from:

- `roles/<role>/defaults/main.yml`: low-precedence optional settings, suited for sensible defaults.
- `roles/<role>/vars/main.yml`: higher-precedence role config, less suited for parameters users should easily override.
- `inventories/staging/group_vars/all.yml`, `group_vars/webservers.yml`: group/environment variables.
- `host_vars/<inventory_hostname>.yml`: per-host overrides of group settings.
- `vars` in play, block, task, or `vars_files`: variables scoped to that declaration.
- `set_fact`: computed during play execution, available **after** the task setting the fact.
- `register`: task results, carrying `rc`, `stdout`, `results`, `failed`, or `skipped` depending on the task.
- Facts from `gather_facts: true` or `ansible.builtin.setup`: system state.
- Extra vars `-e`: very high precedence; handy for testing, yet can mask missing variables in real inventories.

A clean lab layout:

```text
diagnostics-lab/
├── inventory/
│   ├── hosts.yml
│   ├── group_vars/
│   │   └── all.yml
│   └── host_vars/
│       └── web01.yml
├── playbooks/
│   └── inspect.yml
└── templates/
    └── app.json.j2
```

`inventory/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.21
```

`inventory/group_vars/all.yml`:

```yaml
---
app_name: catalog
app_port: 8080
app_enabled: true
```

`inventory/host_vars/web01.yml`:

```yaml
---
app_port: 8081
```

With this inventory, `web01` receives `app_port=8081` because the host var overrides the group var. This IP is a documentation address, not a real SSH target.

To view effective inventory variables for a single host:

```bash
ansible-inventory -i inventory/hosts.yml --graph

# May emit sensitive data: run only in an authorized environment.
ansible-inventory -i inventory/hosts.yml \
  --host web01
```

**Note:** `ansible-inventory --host` shows only inventory data loaded by the tool, missing variables generated during playbook execution like `set_fact` or `register` outputs. Runtime values must be checked inside the play. Never dump all production `hostvars` to shared logs.

### 4.1. Variable Precedence Is Not a Jinja2 Bug

If a variable **is defined yet holds the wrong value**, check precedence. For example, a play containing:

```yaml
vars:
  app_port: 9000
```

can override `app_port` from `group_vars` per Ansible precedence order. Extra vars `-e app_port=9999` normally override all of those. Never guess the final value simply by reading one line in `group_vars/all.yml`.

In reusable roles, `vars` passed at role invocation override role defaults:

```yaml
roles:
  - role: myorg.web_app
    vars:
      app_port: 8082
```

Establish **one canonical source** per critical config variable, use clear names/namespaces, and override only intentionally. When multiple sources exist, document which layer wins under project policy.

### 4.2. Host Context Errors

`inventory_hostname` is the host name in inventory; `ansible_host` can be the connection address. `host_vars` filenames must match the inventory host name, not necessarily the IP or real FQDN if they differ.

Variables of another host can be read via `hostvars`:

```yaml
- name: Read variable of another host when present
  ansible.builtin.debug:
    msg: "{{ hostvars['web01']['app_port'] }}"
  when:
    - "'web01' in hostvars"
    - hostvars['web01']['app_port'] is defined
```

Do not assume another host's facts are available: with `gather_facts: false`, facts like OS family will be absent unless a valid cache or `setup` task ran earlier. In multi-group plays, verify the target host actually exists in inventory.

## 5. Required Variables Must Fail Clearly; Only Optional Variables Need Defaults

A solid strategy classifies inputs:

- **Required:** must come from the deployer, secret manager, or inventory; missing values must fail before modifying hosts.
- **Optional:** has a safe default suitable across all environments where the role runs.
- **Computed:** exists only after a task, fact, or parsing step; must be checked at usage time.

Example with required `db_host` and optional `db_port`:

```yaml
- name: Validate input data before applying configuration
  ansible.builtin.assert:
    that:
      - db_host is defined
      - db_host | default('', true) | string | trim | length > 0
      - db_port | default(5432) | int > 0
      - db_port | default(5432) | int < 65536
    fail_msg: "Missing db_host or invalid db_port."
```

This task uses `default('')` **purely to make the assertion expression safe**, never to supply a real hostname. When `db_host` is missing, Ansible stops early instead of writing a database config pointing to a bogus endpoint. If `db_host` can hold secrets (e.g., an embedded password URL), keep it out of logs.

The `mandatory` filter can fail immediately when a variable is undefined, especially if a project disables strict undefined behavior:

```yaml
- name: Require mandatory variable to be present
  ansible.builtin.debug:
    msg: "Declared DB host={{ db_host | mandatory }}"
```

**Never use that `debug` pattern for passwords or secrets**; it only illustrates the filter with non-sensitive values. `mandatory` checks **definedness**, not empty strings, `null`, or valid formats. Explicit `assert` tasks are better for schema/range checks.

### 5.1. Role Defaults

When a role has sensible defaults, place them in `roles/myorg.web_app/defaults/main.yml` (matching your project's role naming convention):

```yaml
---
web_listen_port: 8080
web_tls_enabled: false
web_allowed_hosts: []
```

If callers omit `web_listen_port`, the role uses a safe, predictable value. Never put production credentials, production database names, or tokens in `defaults/main.yml`. For required secrets, use `assert` and Vault/secret managers.

## 6. `default`: Guarding Inputs Without Masking Bugs

Jinja2's `default` filter is best reserved for variables that are **genuinely optional**:

```yaml
- name: Use default for optional log level
  ansible.builtin.debug:
    msg: "{{ app_log_level | default('info') }}"
```

If `app_log_level` is undefined, the result is `info`; if set to `"debug"`, the result is `debug`.

Pitfall to watch for:

```yaml
# Right when false is a valid value.
enabled: "{{ requested_enabled | default(false) | bool }}"

# Caution: true triggers fallback even for false, 0, or empty string.
port: "{{ requested_port | default(8080, true) | int }}"
```

If `requested_port=0` carries special meaning like "pick an ephemeral port," the second expression silently replaces it with `8080`. Keep "missing" distinct from valid special values.

### 6.1. Nested Dictionaries

Given:

```yaml
app_config:
  database:
    host: db.internal.example
```

An optional nested key can be read safely as:

```yaml
- name: Read optional DB port
  ansible.builtin.debug:
    msg: >-
      {{ (app_config | default({})).get('database', {}).get('port', 5432) }}
```

This assumes `app_config` and `database` (if present) are dictionaries. If either is `null` or a string, `.get` can fail; validate schema first. On modern Ansible/Jinja, chained access like `app_config.database.port | default(5432)` often falls back when intermediate attributes are missing, yet **do not rely on `default` to turn wrongly typed data into valid input**.

For stricter schema enforcement:

```yaml
- name: Validate app_config structure
  ansible.builtin.assert:
    that:
      - app_config is defined
      - app_config is mapping
      - app_config['database'] is defined
      - app_config['database'] is mapping
      - app_config['database']['host'] is defined
```

Use bracket notation for dictionary access, especially when key names collide with dict methods/attributes such as `items`, `keys`, `values`, or `update`. For example, `data['items']` is unambiguous compared to `data.items`, which can resolve to the dictionary method.

## 7. `omit`: Dropping a Module Parameter, Not a General Config Value

When a module option should be omitted entirely if its variable is unset, use `default(omit)`:

```yaml
- name: Create user with optional shell
  ansible.builtin.user:
    name: "{{ service_user_name }}"
    shell: "{{ service_user_shell | default(omit) }}"
    state: present
```

If `service_user_shell` is undefined, Ansible drops the `shell` parameter completely so the module/OS applies its default. This is **different** from passing `""` or `null`.

Never use `omit` as a string value written into JSON or templates. `omit` is a special placeholder for module parameters. When chaining filters after `default`, Ansible docs mention patterns like `default(None) | some_filter or omit` for specific cases, though `or omit` can accidentally drop valid falsey values. Keep logic simple or split into separate tasks/`when` blocks when omitting truly matters.

**Dangerous anti-pattern:** setting `password: "{{ secret | default('changeme') }}"` on production accounts just to avoid undefined errors. When the secret manager fails to supply the variable, the playbook creates a weak password instead of stopping. Always fail and fix the secret source.

## 8. `undef()`: Explicitly Undefining Inherited Values

Ansible provides the Jinja2 function `undef()` (added in `ansible-core` 2.12) to mark a variable undefined, notably to disable a value inherited from a lower-precedence scope.

Illustrative example:

```yaml
- name: Run with credential variable undefined inside block
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    api_credential: "PLACEHOLDER_LAB_ONLY"

  tasks:
    - name: Block-scoped variable example
      block:
        - name: Prove variable is now undefined
          ansible.builtin.assert:
            that:
              - api_credential is undefined
      vars:
        api_credential: "{{ undef('Credential for this block must not be inherited') }}"
```

This pattern demonstrates **only the semantics of `undef()`**, not a mechanism to rotate or purge exposed secrets. When rotating credentials, revoke/rotate tokens and audit actual access.

Do not use `undef()` as a routine workaround for typos or broken inventory sources. It is meant for deliberate scope and precedence control. To find where a variable originates, inspect role defaults, host/group vars, play vars, and extra vars rather than masking it.

## 9. `when` Is a Jinja2 Expression—Do Not Wrap in `{{ }}`

In Ansible, `when` is evaluated as a **raw Jinja2 expression**. This is an important difference from templated strings in `msg` or `dest`.

Correct:

```yaml
- name: Run configuration when feature is enabled
  ansible.builtin.debug:
    msg: "Feature is enabled"
  when: feature_enabled | bool
```

Avoid:

```yaml
# Bad practice: do not put {{ }} inside when.
- name: Pattern to fix
  ansible.builtin.debug:
    msg: "Feature is enabled"
  when: "{{ feature_enabled }}"
```

The second form can trigger conditional-templating warnings or fail depending on value and Ansible version. Write the expression directly, using parentheses to group operations when needed.

The same applies to `changed_when` and `failed_when`: write expressions directly, **without** wrapping in `{{ }}`.

### 9.1. Single Expressions, `and`/`or`/`not`, and Condition Lists

```yaml
- name: Run only when enabled and port is valid
  ansible.builtin.debug:
    msg: "Allowed to configure service"
  when:
    - app_enabled | default(false) | bool
    - (app_port | default(0) | int) >= 1024
    - (app_port | default(0) | int) <= 65535
```

A **list** under `when` requires all conditions to be true, equivalent to logical `and`. For `or`, write an expression:

```yaml
- name: Run for two permitted environments
  ansible.builtin.debug:
    msg: "Task permitted"
  when: environment_name in ['staging', 'lab']
```

Or combine them:

```yaml
- name: Allow maintenance only when approved
  ansible.builtin.debug:
    msg: "Maintenance gate passed"
  when: >
    (environment_name == 'lab' or environment_name == 'staging')
    and (maintenance_approved | default(false) | bool)
```

`when: >` is a YAML folded scalar; Ansible receives the Jinja2 expression after YAML folding, with no double curly braces. Avoid long, hard-to-review chains of unparenthesized `and`/`or`.

### 9.2. Guarding Against Undefined Before Comparing

A conditional can fail immediately if it references an absent variable:

```yaml
# Fails when app_enabled does not exist (depending on version/strict undefined config).
when: app_enabled

# Safe when this variable is optional.
when: app_enabled | default(false) | bool

# Use only if required (prefer assert over silent skipping).
when: app_enabled is defined and (app_enabled | bool)
```

If `app_enabled` is **required**, run `ansible.builtin.assert` beforehand with a clear error message rather than using `default(false)` and letting the task silently skip.

### 9.3. String `"false"` Is Not Boolean False

Inputs from extra vars like `-e flag=false` or CI variables are often **strings**. For boolean logic, use real YAML booleans (unquoted `true`/`false`) or the `bool` filter.

```yaml
vars:
  service_enabled: "false"  # String
  service_paused: false     # YAML boolean

tasks:
  - name: Interpret string boolean properly
    ansible.builtin.debug:
      msg: "Runs only when genuinely enabled"
    when: service_enabled | bool

  - name: Run when service is not paused
    ansible.builtin.debug:
      msg: "Service is not paused"
    when: not service_paused
```

The first task **is skipped** because `"false" | bool` is false. The second runs because `service_paused` is boolean `false`. Avoid `when: service_enabled == "true"` if callers might pass `"True"`, `"yes"`, or a boolean; define the data contract first.

Use `bool` only on valid boolean-like inputs. Arbitrary strings like `"enabled-for-sure"` should not slip through silently; validate allowed values before converting:

```yaml
- name: Verify toggle variable is within allowed boolean values
  ansible.builtin.assert:
    that:
      - service_enabled | string | lower in ['true', 'false', 'yes', 'no', '1', '0']
    fail_msg: "service_enabled must be a valid boolean value."
```

Strict type policies sometimes require `service_enabled is boolean` when callers must pass real YAML booleans. Pick **one consistent input convention** rather than mixing strings and booleans unpredictably.

### 9.4. Numeric Comparisons Require Type Conversion

```yaml
vars:
  app_port: "8080"

tasks:
  - name: Check port is in valid TCP range
    ansible.builtin.assert:
      that:
        - (app_port | int) >= 1
        - (app_port | int) <= 65535
```

Do not compare strings like `"100" > "20"` expecting numeric ordering; lexicographical comparison yields the opposite result. For critical inputs, validate integer format before calling `int`, since casting invalid text can fall back to `0` unexpectedly.

## 10. Conditionals Depending on Facts, `register`, and Loops

### 10.1. `gather_facts: false` Means Facts Might Not Exist

Example:

```yaml
- name: Wrong assumption that facts always exist
  hosts: all
  gather_facts: false

  tasks:
    - name: OS-dependent task
      ansible.builtin.debug:
        msg: "Debian family"
      when: ansible_facts['os_family'] == 'Debian'
```

On hosts without cached facts and without `setup` running first, `ansible_facts['os_family']` does not exist. Instead of using `default('Debian')`—which would treat every host as Debian—enable fact gathering or run `setup` explicitly:

```yaml
- name: Gather facts then pick matching branch
  hosts: all
  gather_facts: true

  tasks:
    - name: Verify OS fact is available
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: "Could not retrieve os_family fact."

    - name: Run only for Debian family
      ansible.builtin.debug:
        msg: "Host is Debian family"
      when: ansible_facts['os_family'] == 'Debian'
```

When bootstrapping hosts without Python, you may need `gather_facts: false` initially while `raw` installs Python, **followed by** `ansible.builtin.setup` in a subsequent play. Never guess production OS families to work around missing facts.

### 10.2. `register` Exists Even When a Task Is Skipped

A `register` task records a result, yet its fields depend on the module and whether the task actually executed. When skipped, it may contain `skipped: true` with no `rc` or `stdout`. Hence:

```yaml
- name: Run check only when enabled
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/diagnostics-lab-marker
  register: marker_check
  changed_when: false
  failed_when: false
  when: perform_marker_check | default(false) | bool

- name: Print only if check ran and found the file
  ansible.builtin.debug:
    msg: "Marker file exists"
  when:
    - marker_check is defined
    - marker_check is not skipped
    - (marker_check.rc | default(1) | int) == 0
```

Here `failed_when: false` is appropriate only because `test -f` returns non-zero to **signal file absence**, an expected branch. Never place `failed_when: false` on package installation or config update tasks to mask real errors.

### 10.3. `when` Inside a Loop Evaluates per Item

```yaml
- name: Process only enabled services
  ansible.builtin.debug:
    msg: "Deploying {{ item['name'] }}"
  loop: "{{ services | default([]) }}"
  when: item['enabled'] | default(false) | bool
```

Sample data:

```yaml
services:
  - name: api
    enabled: true
  - name: batch
    enabled: false
```

Only `api` executes. If `services` is undefined, `default([])` skips the entire loop; that is reasonable **if `services` is genuinely optional**. If at least one service is required, assert first:

```yaml
- name: Require non-empty service list
  ansible.builtin.assert:
    that:
      - services is defined
      - services is sequence
      - services is not string
      - services | default([]) | length > 0
    fail_msg: "services must be a non-empty list."
```

### 10.4. Static Import vs Dynamic Include Changes `when` Behavior

With `ansible.builtin.import_tasks` (static), the condition is attached to each imported task and can be **re-evaluated per task**. With `ansible.builtin.include_tasks` (dynamic), the condition decides **whether to include the file at that moment**, without automatically attaching itself to every task inside in the same way.

Example:

```yaml
- name: Import task file when feature is not ready
  ansible.builtin.import_tasks: prepare.yml
  when: feature_ready is not defined
```

If the first task in `prepare.yml` sets `feature_ready`, subsequent imported tasks can skip because the condition is no longer true. That is an **evaluation timing** behavior, not Ansible ignoring task order.

When you want to decide **whether to run the entire task file once**, use:

```yaml
- name: Include once based on condition
  ansible.builtin.include_tasks: prepare.yml
  when: feature_ready is not defined
```

Always check the behavior of `import` vs `include`, especially inside reusable roles or playbooks.

## 11. `failed_when` and `changed_when` Take Raw Expressions

Just like `when`, these two fields are expressions—never wrap them in `{{ }}`.

```yaml
- name: Run configuration verification command
  ansible.builtin.command:
    argv:
      - /usr/local/bin/my-app
      - --verify-config
  register: verify_result
  changed_when: false
  failed_when: verify_result.rc != 0
```

`/usr/local/bin/my-app` is an illustrative path for an actual validation binary provided by the deployer. On read-only checks, `changed_when: false` keeps the recap accurate.

A list of conditions under `failed_when` is combined with logical `and`. To fail when **any one of several conditions** is true, use `or` explicitly:

```yaml
- name: Verify valid command output
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - '%s\n'
      - READY
  register: app_status
  changed_when: false
  failed_when: >
    app_status.rc != 0
    or 'READY' not in app_status.stdout
```

Never write `failed_when: "{{ app_status.rc != 0 }}"`. If the expression raises an undefined error, check the task result structure and field names rather than setting `failed_when: false`.

## 12. Jinja2 Renders on the Controller; Target Files Live on Managed Hosts

`ansible.builtin.template` reads the `.j2` source **on the controller** (usually from a role's `templates/` directory or relative to the playbook), renders Jinja2, and transfers the content to `dest` on the target host. Filters, lookups, and variables are evaluated before the file reaches the target.

Data flow:

```mermaid
flowchart LR
    A["Inventory, play vars, facts, registered values"] --> B["Jinja2 context on controller"]
    C["templates/app.conf.j2 on controller"] --> B
    B --> D{"Valid render?"}
    D -->|No| E["Task fails: undefined / syntax / filter"]
    D -->|Yes| F["Rendered content"]
    F --> G{"Validate / dest write permissions pass?"}
    G -->|No| H["Task fails: target unchanged"]
    G -->|Yes| I["Host receives config file"]
    I --> J["Health check / handler if needed"]
```

Because Jinja renders on the controller, missing-variable errors are not fixed by installing Jinja2 on the target host. Still, `template` requires a working connection and module execution capability on the managed host. Template files must be saved as UTF-8.

### 12.1. Jinja Delimiters and Where They Belong

| Syntax | Meaning | Example |
| --- | --- | --- |
| `{{ expression }}` | Outputs expression result into template/string. | `port={{ app_port }}` |
| `{% if condition %}` | Conditional branch inside a template file. | `{% if app_enabled %}...{% endif %}` |
| `{% for item in items %}` | Loops while rendering template content. | `{% for host in backends %}...{% endfor %}` |
| `{# comment #}` | Jinja comment omitted from output. | `{# generated file #}` |
| `{% raw %} ... {% endraw %}` | Preserves literal Jinja-like syntax in output. | Used when outputting `{{ another_engine }}` literally. |

**Distinction:** `when` in a playbook is a raw expression with no `{{ }}`; inside a `.j2` file, `{{ }}` is needed to **emit values**. Never use Jinja `{% for %}` blocks as a YAML task loop inside a playbook; use `loop`/`with_...` instead.

### 12.2. YAML Requires Quotes When a Value Begins with a Jinja Expression

Syntax error:

```yaml
vars:
  rendered_path: {{ app_root }}/config.json
```

Valid:

```yaml
vars:
  rendered_path: "{{ app_root }}/config.json"
```

The YAML parser treats leading curly braces as a flow mapping, failing before Jinja2 ever runs. For module parameters, whenever a value starts with `{{ ... }}`, quote the entire scalar.

### 12.3. Indentation, Whitespace, and Output as Real Config Data

Example Nginx template:

```jinja2
upstream backend {
{% for node in backend_nodes %}
    server {{ node['host'] }}:{{ node['port'] | int }};
{% endfor %}
}
```

If `backend_nodes` is undefined or a string instead of a list of dictionaries, rendering can fail or produce invalid configuration. For whitespace-sensitive formats like YAML, Python, or Nginx, extra blank lines or tabs can break validation. Use template tests, typed filters, and application syntax validators.

Jinja2 supports `{%-` and `-%}` for whitespace trimming. While useful in some templates, they can also **collapse two config lines into one**, breaking the target file. Never sprinkle whitespace-trimming markers everywhere just to "beautify output" without validating the rendered structure.

## 13. Filter and Data-Type Errors During Rendering

Some Jinja errors look like undefined variables yet are actually **wrong data types**:

| Expression | Error / Surprise | Proper Fix |
| --- | --- | --- |
| `app['port']` | `app` missing or lacks key. | Verify `app is mapping` and key existence using `assert`. |
| `app.items` | Resolves to dict method instead of key `items`. | Use `app['items']`. |
| `"8080" > 1024` | String and integer do not compare numerically. | Cast `app_port | int` after validation. |
| `"false"` in conditional | Non-empty string, not boolean false. | Use `bool` on valid input or unquoted YAML boolean. |
| `service_list | join(',')` | `service_list` missing or unexpected type. | Check `is sequence` and `is not string` before joining. |
| `undefined_val | int` | Cannot cast non-existent variable to int. | Required → `assert`; optional → `default(0) | int` if meaningful. |
| `data | from_json` | Data may not be valid JSON. | Verify source and format; do not swallow parse errors. |
| Missing `some_filter` | Filter belongs to another collection or wrong FQCN. | Run `ansible-doc -t filter <name>`, install matching collection. |
| `lookup('env', 'KEY')` empty | Environment variable not exported to Ansible process. | Check controller/runner environment and secret policy. |
| `lookup('file', '/path')` not found | Lookup runs on controller, not managed host. | Use controller path or `slurp` for remote files. |

To preserve native types, avoid converting everything to strings prematurely. For instance, `to_json` properly renders booleans, integers, and escaped strings in JSON files. Never build JSON via string concatenation when values can contain quotes, backslashes, or Unicode characters.

### 13.1. Caution with Secrets in Filters and Lookups

`lookup('ansible.builtin.env', 'APP_TOKEN')` reads the **controller's** environment, not the target's. In AWX/Automation Controller, that means the job/Execution Environment container, where secret injection must be managed by the platform. When missing, never use `default('dummy-password')` and let the playbook proceed.

For credentials, use Ansible Vault or a secret manager and validate required variables beforehand. `no_log: true` reduces exposure in task output, yet does not stop leaks in target files, other debug tasks, system logs, or downstream programs consuming the secret.

## 14. Using `template.validate` to Block Broken Rendered Configs

A template that renders without Jinja errors **does not guarantee** valid application configuration. Jinja can succeed while producing invalid JSON/YAML/Nginx syntax or out-of-range values. `ansible.builtin.template` provides `validate` to run a validation command against **a temporary file on the target host** before replacing `dest`.

Example generating JSON and checking syntax with Python:

```yaml
- name: Render JSON and update only if valid
  ansible.builtin.template:
    src: ../templates/app.json.j2
    dest: /tmp/ansible-diagnostics/app.json
    mode: "0600"
    validate: "/usr/bin/python3 -m json.tool %s"
```

How it works:

- `src` is the template on the controller, resolved relative to the playbook/role; `dest` is the target file on the host executing the task.
- Ansible renders content first, writes it to a temp file, and runs the validation command on the target host. If validation fails, `dest` is not replaced with the broken candidate.
- `%s` is the placeholder Ansible replaces with the temp file path. The `validate` command is **not** run through a shell; do not include pipes, redirects, or shell expansions.
- `/usr/bin/python3` assumes Python exists at that path on the lab host. On other hosts, verify the real interpreter/tool path.
- `validate` verifies only what the checker actually tests. `python3 -m json.tool` checks **JSON syntax**, not that the service will start, business schema is right, or secrets are safe.

For Nginx/HAProxy configs, substitute the corresponding syntax checker installed on the host and verify whether checking an isolated **temp file** works for that tool. Some tools require the full include tree and cannot validate a single temp file standalone; design checks appropriately rather than faking a passing command.

### 14.1. Backups and Safe Updates

For critical files, `backup: true` on `template` keeps a backup of the previous `dest` file when changed:

```yaml
- name: Render lab config keeping old backup
  ansible.builtin.template:
    src: ../templates/app.json.j2
    dest: /tmp/ansible-diagnostics/app.json
    mode: "0600"
    backup: true
    validate: "/usr/bin/python3 -m json.tool %s"
```

Keeping a backup aids investigation or file rollback, yet **does not equal** rolling back an entire service. For changes affecting live services, also check reloads/restarts, health endpoints, dependencies, and post-apply recovery plans.

## 15. Hands-On Lab: Reproducing Undefined and Fixing with `assert`, Type Casting, and `validate`

This lab runs **on a Linux controller** without touching production inventory or requiring Ansible Vault or root privileges. Assumed directory layout:

```text
diagnostics-lab/
├── playbooks/
│   └── render.yml
└── templates/
    └── app.json.j2
```

### 15.1. Write a Playbook with a Missing Required Variable

`playbooks/render.yml`:

```yaml
---
- name: Variable, conditional, and template diagnostics lab
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: diagnostics-demo
    app_enabled: "false"

  tasks:
    - name: Require app_port to be supplied
      ansible.builtin.assert:
        that:
          - app_port is defined
          - (app_port | default(0) | int) >= 1
          - (app_port | default(0) | int) <= 65535
        fail_msg: "Please provide app_port in range 1..65535."

    - name: Confirm app_enabled evaluates to false
      ansible.builtin.assert:
        that:
          - not (app_enabled | bool)

    - name: Create dedicated lab directory
      ansible.builtin.file:
        path: /tmp/ansible-diagnostics
        state: directory
        mode: "0700"

    - name: Render JSON config with validation
      ansible.builtin.template:
        src: ../templates/app.json.j2
        dest: /tmp/ansible-diagnostics/app.json
        mode: "0600"
        backup: true
        validate: "/usr/bin/python3 -m json.tool %s"

    - name: Read rendered file back
      ansible.builtin.slurp:
        src: /tmp/ansible-diagnostics/app.json
      register: config_file

    - name: Verify rendered data after type conversion
      ansible.builtin.assert:
        that:
          - (config_file.content | b64decode | from_json)['name'] == app_name
          - (config_file.content | b64decode | from_json)['enabled'] == false
          - (config_file.content | b64decode | from_json)['port'] == (app_port | int)
        success_msg: "JSON is valid and values are verified."
```

Here `app_port is defined` verifies scope presence, while `int` enables numeric comparison and JSON rendering. `app_enabled: "false"` is intentionally a **string** so you can see why type conversion is needed before conditionals and JSON output.

### 15.2. Write a Properly Typed JSON Template

`templates/app.json.j2`:

```jinja2
{
  "name": {{ app_name | to_json }},
  "enabled": {{ (app_enabled | bool) | to_json }},
  "port": {{ (app_port | int) | to_json }}
}
```

The `{{ ... }}` pairs here are **correct** because they live inside a Jinja2 template file and emit values into JSON. `to_json` ensures strings are quoted/escaped, booleans become JSON `true`/`false`, and `port` renders as an integer rather than a digit string.

### 15.3. Run Syntax Check, Then Intentionally Hit the Missing Variable Error

From `diagnostics-lab`:

```bash
ansible-playbook -i localhost, playbooks/render.yml --syntax-check

# Expected to FAIL reporting app_port is required.
ansible-playbook -i localhost, playbooks/render.yml
```

`--syntax-check` can succeed even when `app_port` is undeclared because it checks playbook syntax/parsability rather than evaluating all Jinja logic/values on hosts. The real run stops at the first `assert` task before creating the config file.

This illustrates pre-action validation: instead of a cryptic undefined failure deep inside a template, the operator gets a clear, deliberate message requiring `app_port`.

### 15.4. Supply the Variable and Inspect the Output

```bash
# -e app_port=8080 passes a value from CLI.
ansible-playbook -i localhost, playbooks/render.yml \
  -e app_port=8080

# On the lab controller, inspect the generated file.
cat /tmp/ansible-diagnostics/app.json
```

Expected output:

```json
{
  "name": "diagnostics-demo",
  "enabled": false,
  "port": 8080
}
```

Passing `-e app_port=8080` in `key=value` format usually supplies `app_port` as a string, and `int` converts it to a number; the resulting JSON has numeric `8080`. You can use `type_debug` in the lab to inspect the input type.

Re-run the same command and observe `template`: with identical inputs and an untouched file, the module should report `ok` (unchanged), demonstrating idempotency.

### 15.5. Introduce Another Template Bug and Observe Validation Protection

On the lab copy, temporarily change one line of `templates/app.json.j2` to:

```jinja2
"name": {{ app_name }},
```

Because `app_name=diagnostics-demo` is not quoted as a JSON string, the rendered output is **invalid JSON**. Re-run with `-e app_port=8080`. Jinja rendering succeeds, yet `validate: "/usr/bin/python3 -m json.tool %s"` fails. The previous valid `dest` file should remain untouched if it existed.

Verify:

```bash
cat /tmp/ansible-diagnostics/app.json
/usr/bin/python3 -m json.tool /tmp/ansible-diagnostics/app.json
```

After observing, restore the template to `"name": {{ app_name | to_json }}` and re-run. **Never intentionally break a live service's config file to reproduce this.**

Next, add an undefined error inside the template with `{{ variable_does_not_exist }}` on a new line. This time Ansible must fail at the **rendering** stage prior to validation; the two errors occur at different gates. Remove the test line afterward.

### 15.6. Inspect an Unexpectedly Skipped Conditional

Add to the lab playbook:

```yaml
    - name: Debug only when feature is enabled
      ansible.builtin.debug:
        msg: "Service enabled"
      when: app_enabled | bool
```

Because `app_enabled` is `"false"`, the task must show `skipped`. Change the value to YAML boolean `true` or pass a controlled input and observe. Avoid `when: app_enabled` on arbitrary strings whose boolean semantics may diverge from intent.

## 16. Practical Diagnostic Command Set and What Each Proves

| Command / Tool | When to Use | What It Does Not Prove |
| --- | --- | --- |
| `ansible --version` | Identify `ansible-core`, Python, config file, collection paths. | Does not prove roles or inventory are valid. |
| `ansible-inventory -i ... --graph` | Verify loaded hosts/groups. | Does not reveal runtime vars or whether tasks will run. |
| `ansible-inventory -i ... --host HOST` | Inspect effective inventory variables for one host. | Never log if hostvars contain secrets; lacks runtime `set_fact`. |
| `ansible-playbook ... --syntax-check` | Catch basic YAML/task/syntax errors. | Does not run tasks or prove templates render for all inputs. |
| `ansible-playbook ... --list-hosts` | See which hosts the play targets. | Does not verify per-host conditionals or connectivity. |
| `ansible-playbook ... --list-tasks` | Inspect statically listable tasks. | Dynamic includes/loops may not be shown fully. |
| `ansible-playbook ... --check --diff` | Preview changes when modules support check/diff. | Not a substitute for real execution; can expose sensitive diffs. |
| `ansible-doc -t filter ...` | Look up collection filters and options. | Does not verify your input matches the filter. |
| `ansible-playbook ... -v/-vv` | See more failure context in lab. | Risks exposing passwords/host vars/responses. |
| `ansible.builtin.debug` / `assert` | Print *non-sensitive* data, check types and conditions. | Never log variables containing passwords/tokens. |
| `ansible-lint` | Warn on anti-patterns and project rules. | Does not prove business logic is right. |

Example commands in increasing order of impact:

```bash
ansible --version

ansible-inventory -i inventory/hosts.yml --graph

ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --list-hosts

# Use only when output contains no sensitive secrets.
ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --check --diff --limit web01
```

`inventory/hosts.yml`, `playbooks/site.yml`, and `web01` are examples; substitute your real project paths and obtain scope approval before running. In multi-host environments, start with a canary or lab.

### 16.1. `debug: var` and `type_debug`

`debug.var` takes a **variable name or expression** and evaluates Jinja directly without wrapping in `{{ }}`:

```yaml
- name: Inspect variable and type in lab
  ansible.builtin.debug:
    msg:
      - "app_port={{ app_port | default('UNDEFINED') }}"
      - "type={{ (app_port | default('UNDEFINED')) | type_debug }}"
      - "is_defined={{ app_port is defined }}"
```

Or:

```yaml
- name: Debug a specific condition
  ansible.builtin.debug:
    var: "(app_port | default(0) | int) > 1024"
```

This is especially useful when `when` skips unexpectedly: evaluate the exact condition against host data. Never run `debug: var=hostvars` in production if variables include secrets; minimize printed fields.

### 16.2. Increasing Verbosity Safely

`-vvv` or `-vvvv` can assist connection or template debugging, yet can also emit hostnames, endpoints, and application data into output. When errors involve passwords/tokens, rely on controller secret logging, `no_log` on relevant tasks, and organizational masking/filtering—never paste raw logs into public channels.

**Do not** set `DEFAULT_UNDEFINED_VAR_BEHAVIOR = false` in `ansible.cfg` just to suppress missing-variable errors. That masks misconfigurations and produces corrupted output; fix variable contracts, role defaults, and `assert` checks instead.

## 17. Building Roles That Prevent Undefined Errors via Data Contracts

For roles reused across environments, separate **sensible defaults** from **required validation**:

```text
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── templates/
        └── web.json.j2
```

`roles/web_config/defaults/main.yml`:

```yaml
---
web_log_level: info
web_tls_enabled: false
web_listen_port: 8080
```

`roles/web_config/tasks/main.yml`:

```yaml
---
- name: Validate required web_config variables
  ansible.builtin.assert:
    that:
      - web_service_name is defined
      - web_service_name | default('', true) | string | trim | length > 0
      - (web_listen_port | int) >= 1
      - (web_listen_port | int) <= 65535
      - web_tls_enabled is boolean
    fail_msg: "Missing web_service_name or invalid role configuration."

- name: Create application config directory
  ansible.builtin.file:
    path: /srv/web-config
    state: directory
    mode: "0750"

- name: Write service JSON file
  ansible.builtin.template:
    src: web.json.j2
    dest: /srv/web-config/web.json
    mode: "0640"
    validate: "/usr/bin/python3 -m json.tool %s"
```

Here `web_service_name` **has no default**, so it must come from inventory or role invocation. `web_tls_enabled` must be a genuine YAML boolean; passing `-e web_tls_enabled=false` as a string will fail per the contract rather than coercing silently. If string extra vars must be supported, document the string policy and use `bool` plus validation consistently.

`roles/web_config/templates/web.json.j2`:

```jinja2
{
  "name": {{ web_service_name | to_json }},
  "port": {{ (web_listen_port | int) | to_json }},
  "tls": {{ web_tls_enabled | to_json }},
  "log_level": {{ web_log_level | to_json }}
}
```

Place `assert` tasks at the **top of the role** so required/type errors fire before creating directories or touching files. If the role consumes secret-manager data, verify the secret exists without printing its contents. Define explicit file ownership and permissions for production; this example demonstrates schema validation, not a full security baseline.

## 18. Quick Reference Table: From Error Message to Fix

| Error or Symptom | Common Cause | Proper Fix |
| --- | --- | --- |
| `'app_port' is undefined` | Undeclared in scope or typo. | Check inventory/role defaults/hostvars; add required `assert` or meaningful default. |
| `dict object has no attribute 'host'` | Missing key or wrong nested data type. | Verify `is mapping` and key via `['host']`; validate schema. |
| `'ansible_facts' has no attribute 'os_family'` | `gather_facts: false`, pre-bootstrap host without Python, or missing fact. | Enable `gather_facts` or run `setup` after bootstrap. |
| `when` warns on templating delimiter | Using `when: "{{ flag }}"`. | Rewrite as `when: flag | bool` or valid expression. |
| `when` executes even with `"false"` | String evaluated differently from boolean. | Use true YAML boolean or `| bool` with input validation. |
| Task skips despite variable seeming set | Different scope, overridden value, or wrong condition type. | Use `debug: var`, `type_debug`, check effective vars. |
| `register.rc` undefined | Task skipped or module does not return `rc`. | Guard with `is not skipped` and `rc | default(...)`; check module contract. |
| `'item' is undefined` | Using `item` outside loop or renamed loop var. | Inspect `loop`/`loop_control.loop_var` and task scope. |
| `Invalid data passed to loop` | Loop variable is string/dict instead of list. | Validate list type rather than hiding bad type with `default([])`. |
| YAML parser fails on `{{ ... }}` | Value starts with Jinja expression without quotes. | Quote the value with `"..."`. |
| Jinja2 `unexpected 'endif'` or `unknown tag` | Mismatched `if/for/endif/endfor` tags. | Inspect `.j2` file, indentation, and delimiters. |
| `No filter named ...` | Wrong filter name, missing collection, or version mismatch. | Run `ansible-doc -t filter`, check dependencies/collection path. |
| `Could not find or access template` | Wrong `src` on controller/role path. | Check role layout and relative paths. |
| `validate failed` | Rendered output rejected by app syntax checker. | Inspect temp file/validate command in lab; fix data or template. |
| JSON/YAML output has broken quotes | String concatenation instead of serializer. | Use `to_json`/`to_nice_yaml` and validate format. |
| One host passes, another fails | Group/host variables or facts differ. | Compare filtered hostvars and facts; scope with `--limit`. |
| `debug` leaks password/SSH key | Dumping full vars or unredacted log output. | Revoke/purge logs, apply `no_log`, narrow scope, rotate leaked secrets. |
| `--check` passes yet real run fails | Module simulation incomplete or missing runtime dependency. | Test on real staging/canary with postconditions; don't over-rely on check mode. |

Do not blanket-ignore failures with `ignore_errors: true`. For diagnostics, a clear early failure is far safer than a "green" job leaving critical config missing.

## 19. Diagnosing Variables and Templates in AWX/Automation Controller or CI

In AWX/Automation Controller, a playbook can work via local CLI yet fail in a job template. Do not immediately blame Jinja2. Compare **inputs and execution context**:

| Aspect | Local Laptop CLI | AWX / Controller / CI | Potential Failures |
| --- | --- | --- | --- |
| Inventory | Local inventory file. | Synced inventory source and job host groups. | Different `host_vars`/`group_vars`, wrong hostname. |
| Extra vars | Operator-supplied `-e`. | Job template extra vars, survey, workflow node, or CI inputs. | Variable not passed; boolean turns into string. |
| Playbook revision | Local Git workspace. | Synced SCM revision or project update job. | Code and templates out of sync by version. |
| Collections/filters | Local Python/Ansible. | Specific Execution Environment image. | Missing filter plugin or version behavioral change. |
| Facts | Facts gathered in current run. | Presence/absence of fact cache, different play scope. | Missing or incomplete `ansible_facts`. |
| Secrets | Shell environment / Vault prompt. | Credential plugins, secret manager, controller injection. | Missing env lookup or uninjected password variable. |
| Connection | Personal SSH/WinRM user and keys. | Machine credential, instance group, job network. | Connection or `become` error rather than undefined var. |
| Runtime | User-selected controller. | EE + runner + callback/logging config. | Wrong local path for lookup/template. |

Recommended investigation sequence:

1. Record **job ID, template name, SCM revision, EE image/version, inventory, and targeted host list**, avoiding secret values.
2. Identify the first failed/skipped task and read the specific variable name or condition in the message.
3. Check input variable names in survey/template, inventory groups, role defaults, and `set_fact`/`register` prior to the failing task.
4. If survey/CI data types changed, inspect `type_debug` on **non-sensitive variables** and compare against the playbook contract.
5. For template/lookup errors, verify the file exists at the job's **project revision**, plugins/filters exist in the EE, and source paths/runtime match.
6. Reproduce in canary/lab with the exact EE, SCM revision, and non-sensitive inputs. Never put secrets in reproduction docs.
7. Fix the root source, add `assert` and negative-input tests, and re-run after approval.
8. Record the final result and update runbooks for faster recognition next time.

**Example:** A staging job template uses a survey with `app_enabled=false`. If the survey emits string `"false"`, a task using `when: app_enabled | bool` skips as intended, yet a role asserting `app_enabled is boolean` fails on the string. Both assumptions cannot hold until the schema is unified. Pick one supported input type, normalize at a single boundary, and test both boolean and string inputs.

Never dump full `hostvars`, `environment`, or `ansible_failed_result` in production jobs when they may contain sensitive data. Even template error messages can leak paths or partial values. Follow log access controls and review contents before sharing.

## 20. Hands-On Exercises and Deliberate Failure Scenarios

### Exercise A — Undefined Error at Two Different Stages

Using `render.yml` from Section 15, run it first without `app_port`. Record the failing task, how many tasks ran, and whether `/tmp/ansible-diagnostics/app.json` was created. Then pass `-e app_port=8080` and re-run.

**Question:** Why did `--syntax-check` pass while `ansible.builtin.assert` stopped the playbook? If `assert` were removed, at which stage inside the template would failure occur?

### Exercise B — Undefined, None, and Falsey Values

Create a lab playbook with:

```yaml
vars:
  max_workers: 0
  feature_enabled: false
  label: ""
  optional_value: null
```

Predict the output of:

```jinja2
{{ max_workers | default(4) }}
{{ max_workers | default(4, true) }}
{{ feature_enabled | default(true) }}
{{ feature_enabled | default(true, true) }}
{{ label | default('default-name') }}
{{ optional_value | default('fallback', true) }}
```

**Requirement:** explain which cases alter valid `0` or `false` values; choose defaults based on operational semantics rather than merely silencing errors.

### Exercise C — Booleans and Numeric Comparison

Test both `"false"` and `false` for `feature_enabled`. Compare the result of:

```yaml
- name: Check boolean after normalization
  ansible.builtin.debug:
    msg: "Enabled"
  when: feature_enabled | bool
```

Next, compare `"100"` against `"20"` as strings versus after `| int`. Explain why numeric operators must not be used on uncast strings.

### Exercise D — Nested Dictionary Errors

Given:

```yaml
app_config:
  database:
    host: db.lab.example
```

Write two ways to handle `port`:

1. `app_config['database']['port']` is **required**: use `assert` to fail clearly.
2. `port` is **optional**: use `default(5432)` or `.get` after confirming dictionary types.

Try replacing `database` with `null` to observe how `default` and `.get` may not resolve **data type mismatches**.

### Exercise E — Template Errors With and Without Jinja Failure

In the lab, trigger two distinct failures:

- Use `{{ missing_key }}` to trigger an undefined error during rendering.
- Remove `to_json` around the application name so Jinja renders cleanly yet produces invalid JSON, causing `validate` to fail.

**Expected takeaway:** recognize the first fails at Jinja rendering and the second at format validation. In both cases, confirm a previously valid `dest` file is not overwritten by the broken candidate.

### Exercise F — Skipped Registered Result

Create a `command` task with `register: result` and `when: false`, then attempt to read `result.rc` unguarded to observe the error. Fix it using `result is not skipped` and `result.rc | default(...)`.

**Question:** Why is `result is defined` insufficient to guarantee `rc` exists? Why should `ignore_errors` not be applied across an entire play?

### Exercise G — Precedence Between Inventory and Extra Vars

Using inventory `web01` from Section 4, run a read-only playbook printing non-sensitive `app_port`. Observe the value from `host_vars`, then test `-e app_port=9090`. Add play-level `vars: app_port: 9000` and record which source wins.

**Requirement:** write out the precedence order for your setup. Remove temporary overrides afterward so other lab exercises are unaffected.

### Exercise H — Diagnosing CI/AWX Without Exposing Secrets

Suppose an AWX job fails with `'db_password' is undefined` while the same playbook passes on a laptop. Design an inspection plan **that never prints the password**, covering credential/secret-manager injection, survey extra vars, Execution Environment, project revision, and role scope. Propose an `assert` that catches a missing password without logging its value, and describe supplying it properly from an authorized source.

## 21. Pre-Deployment Verification and Acceptance Checklist

A fix for variable/template bugs is complete only when the applicable criteria below are met:

| Check | Pass Condition | If Not Met |
| --- | --- | --- |
| **Syntax** | Playbook passes `--syntax-check`; YAML quotes/indentation valid. | Fix parser issues before running modules. |
| **Scope** | Variables have clear sources and exist on target hosts/tasks. | Check inventory, role vars/defaults, `set_fact`/`register`, `-e`. |
| **Data Schema** | Required vars enforced by `assert`; optional vars have safe defaults. | Do not hide missing inputs with careless fallbacks. |
| **Booleans/Numbers** | Clear type contracts and normalization at defined boundaries. | Handle `"false"`/`false`, `"8080"`/`8080`. |
| **Conditionals** | `when`/`failed_when`/`changed_when` omit `{{ }}` and test negative paths. | Split expressions; debug safely. |
| **Template Render** | Valid Jinja syntax/filters; nested data matches schema. | Inspect `.j2` files and EE dependencies. |
| **Format Validation** | Output passes app-specific syntax/config checker. | Add `validate` or dedicated lab tests. |
| **Data Security** | No secrets in debug/diff/logs; files have proper mode/owner. | Use Vault/secret manager, `no_log`, log access controls. |
| **Host Targeting** | Inventory/`--limit`/job template targets only approved hosts. | Stop before touching production. |
| **Idempotency** | Re-runs with same inputs cause no unintended changes. | Check template whitespace, dynamic values, and handlers. |
| **Runtime** | Tested in lab/canary with exact `ansible-core`/collections/EE and privileges. | Do not assume local CLI matches AWX job context. |
| **Postconditions** | Service accepts config and health checks pass where applicable. | Do not rely solely on `template` returning `ok`. |

**Concise workflow:** locate first failing task → classify parser/variable/conditional/template/module → verify variable types and origins → fix at the contract → run syntax/check/lab → verify files/health → test on canary → record change evidence. This is far more effective than scattering `default` and `ignore_errors` just to turn jobs green.

## 22. References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): declaring variables, dictionary access, sources, and precedence.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when`, `defined`, booleans, loops, import/include, and debugging conditionals.
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html): expressions, template context, lookups/filters, and controller-side evaluation.
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): `default`, `mandatory`, `omit`, type and data handling.
- [Ansible — The undef function](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating_undef.html): intentionally undefining lower-precedence variables with `undef()`.
- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): `src`, `dest`, `backup`, `validate`, and Jinja2 rendering.
- [Ansible — Assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): validating inputs before modifying hosts.
- [Ansible — Debug module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html): `var`, `msg`, and diagnostic printing.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, skip, unreachable, and failure-stop options.
- [Ansible — Controlling precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence across configuration, command line, playbook keywords, and variables.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of simulated checks.
- [Jinja — Template Designer Documentation](https://jinja.palletsprojects.com/en/stable/templates/): delimiters, filters, tests, and whitespace control.

**Key Takeaway:** An `undefined variable` error signals a need to clarify **data origin and requirement status**; `when` must be written as a raw Jinja2 expression, while `.j2` templates must render valid types and syntax. Use `assert` to fail early on required inputs, `default`/`omit` for genuinely optional ones, verify precedence and types, and validate rendered output and health in a lab before rolling out across multiple machines.
