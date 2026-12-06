# Validating Input Types and Constraints with `assert`

## Learning Objectives

After this lesson, you will be able to:

- Use the `ansible.builtin.assert` module to validate input variables before running tasks that alter configuration.
- Distinguish a **defined variable**, a **properly typed variable**, and a **variable satisfying business rules**.
- Apply Jinja2 tests such as `is defined`, `is string`, `is integer`, `is boolean`, `is mapping`, and `is sequence` alongside comparisons and regular expressions.
- Validate value ranges, strings, lists, dictionaries, and cross-parameter dependencies.
- Diagnose errors caused by YAML, `--extra-vars`, type casting, and variable precedence.
- Design early input validation in `pre_tasks` or roles to operate consistently across many Ansible hosts.

## 1. Why Validate Inputs Before Running a Playbook?

In infrastructure configuration automation, playbooks regularly receive variables from inventory, `group_vars`, `host_vars`, role defaults, variable files, or `--extra-vars`. The same playbook may deploy an application to dozens of machines, with each environment supplying its own values.

Suppose a service-management playbook accepts these parameters:

| Variable | Expected Valid Value | If Input Is Wrong |
| --- | --- | --- |
| `app_port` | Integer from 1 to 65535 | Service fails to bind or opens the wrong port |
| `replica_count` | Integer from 1 to 10 | Creates too few or too many instances |
| `enable_tls` | Boolean `true`/`false` | Confuses string `"false"` with a Boolean value |
| `deploy_env` | One of `dev`, `staging`, `production` | Deploys to the wrong environment or picks an unintended branch |
| `allowed_regions` | Non-empty list with elements in an allowed set | Provisions resources into unapproved regions |

If `app_port` is written as `"8080"` (a string) instead of `8080` (an integer), one module or template may coerce it silently while another fails at runtime. Results vary by consumer, causing failures to surface late and making debugging harder.

**`ansible.builtin.assert` halts the playbook with a clear message whenever inputs fail to meet conditions.** Rather than installing packages, creating directories, or editing files before noticing bad variables, you validate configuration prior to impactful tasks.

```text
Inventory / group_vars / host_vars / vars_files / extra_vars
                           |
                           v
                  Input variable data
                           |
                           v
              ansible.builtin.assert
                 /                 \
              PASS                 FAIL
               |                     |
               v                     v
      Proceed with          Fail host early, clearly
      config tasks          reporting unmet constraint
               |
               v
         Read PLAY RECAP
```

Note: `assert` enforces **conditions defined by the author**. If conditions are incomplete or flawed, `assert` can still pass even when values are unsuitable in reality. Nor does it replace testing connectivity, permissions, resource existence, or application behavior.

## 2. Basic Syntax of `ansible.builtin.assert`

Example validating two variables defined in a play:

```yaml
---
- name: Validate configuration parameters
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_port: 8080
    deploy_env: staging

  tasks:
    - name: Confirm data is valid
      ansible.builtin.assert:
        that:
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - deploy_env in ['dev', 'staging', 'production']
        fail_msg: "Invalid deployment parameters."
        success_msg: "Deployment parameters validated."
        quiet: true
```

In this task:

- `that` takes **a list of conditional expressions**. Every expression must evaluate to true for the task to pass.
- `fail_msg` is the message shown when any condition fails; provide actionable guidance for operators.
- `success_msg` is an optional message shown when all conditions pass.
- `quiet: true` suppresses verbose per-expression output for successful checks.

Expressions inside `that` use Ansible/Jinja2 conditional syntax, **without wrapping in `{{ ... }}`**. If a condition is long or contains quotes or special characters, wrap the whole expression as a YAML string:

```yaml
- name: Validate application name
  ansible.builtin.assert:
    that:
      - "app_name is string and app_name is match('^[a-z][a-z0-9-]{2,39}$')"
    fail_msg: "app_name must be 3-40 characters of lowercase letters, digits, or hyphens."
```

The FQCN `ansible.builtin.assert` clarifies that the module comes from `ansible-core`. It runs as an action plugin evaluating conditions on the **control node** using each host's variable context. The `assert` task itself does not require Python execution on target machines; however, other tasks in the play such as `gather_facts` or configuration tasks still need connectivity. Setting `gather_facts: false` and placing `assert` at the top of the play lets you validate inputs before interacting with target hosts.

### Success and Failure Output

With valid inputs, the task normally prints:

```text
TASK [Confirm data is valid] ***************************************
ok: [localhost]
```

When a condition fails—for example, `app_port` exceeds 65535—output resembles:

```text
TASK [Confirm data is valid] ***************************************
fatal: [localhost]: FAILED! => {
    "assertion": "app_port <= 65535",
    "changed": false,
    "evaluated_to": false,
    "msg": "Invalid deployment parameters."
}
```

Exact formatting depends on callback plugins and Ansible version. `assert` makes no configuration changes; when checks succeed, it typically reports `changed: false`. When a check fails, the host fails under standard task error handling, catching issues before impactful tasks run.

## 3. Three Validation Layers: Existence, Type, and Constraints

A variable is fit for use when it passes all three checks.

### 3.1. Is the Variable Defined?

Use `is defined` or `is not defined`:

```yaml
- name: Ensure environment code was provided
  ansible.builtin.assert:
    that:
      - deploy_env is defined
    fail_msg: "Missing deploy_env variable in configuration."
```

`is defined` checks only whether the variable exists in context. It **does not guarantee the variable holds a useful value**. For instance:

```yaml
deploy_env: null
```

The variable is still defined yet holds `null` (Jinja2: `none`). You can add checks:

```yaml
- name: Ensure environment is non-empty
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env is not none"
      - "deploy_env is string and (deploy_env | trim | length) > 0"
```

In this example, `and` relies on Jinja2 short-circuit evaluation: if the variable is undefined, later clauses in the same expression do not evaluate its value.

When validating multiple fields inside a dictionary, **check the parent structure in an earlier task** before inspecting its contents. This produces clearer error messages and avoids referencing keys on missing objects.

### 3.2. Does the Variable Have the Right Type?

Common Jinja2 tests in Ansible:

| Test | What It Confirms | Valid Example | Notes |
| --- | --- | --- | --- |
| `x is string` | Value is a string | `"deploy"` | `"8080"` is a string even though it looks numeric |
| `x is integer` | Value is a whole number, not a Boolean | `8080` | Suited for ports and counts |
| `x is number` | Value is numeric | `3.5` | Broader than `integer`; too loose for port numbers |
| `x is boolean` | Value is Boolean | `true` or `false` | String `"true"` is not Boolean |
| `x is mapping` | Value is a dictionary/mapping | `{name: api}` | Verify before accessing `x['name']` |
| `x is sequence` | Value is sequence-like | `[a, b]` | Also matches strings or mappings; exclude them explicitly |
| `x is none` | Value is null | `null` | Distinct from an undefined variable |
| `x is defined` | Variable is defined | `foo: null` | Does not validate type or content |

**Common list pitfall:** `is sequence` alone does not guarantee a YAML list. Strings are sequences too. When requiring a list of regions, check:

```yaml
- name: Validate list variable
  ansible.builtin.assert:
    that:
      - "allowed_regions is sequence"
      - "allowed_regions is not string"
      - "allowed_regions is not mapping"
      - "(allowed_regions | length) > 0"
    fail_msg: "allowed_regions must be a non-empty list."
```

This snippet assumes `allowed_regions` is already defined. For external inputs, check `is defined` beforehand.

### 3.3. Is the Value Within Allowed Bounds?

Type checking is only the first step. `app_port: -1` is an integer yet an invalid port. A worker count of `0` may be an integer yet fail deployment requirements.

```yaml
- name: Validate resource limits
  ansible.builtin.assert:
    that:
      - "app_port is integer and app_port >= 1 and app_port <= 65535"
      - "replica_count is integer and replica_count >= 1 and replica_count <= 10"
    fail_msg: "Port or replica count is outside allowed bounds."
```

You can write chained comparisons concisely:

```yaml
- "app_port is integer and 1 <= app_port <= 65535"
```

However, when reporting errors to users, splitting into smaller assertions makes it clearer which specific constraint failed.

## 4. Essential Real-World Validation Patterns

### 4.1. Constraining Values to an Allowlist

Avoid accepting arbitrary strings for environment names:

```yaml
- name: Verify supported environment
  ansible.builtin.assert:
    that:
      - "deploy_env is string"
      - "deploy_env in ['dev', 'staging', 'production']"
    fail_msg: "deploy_env must be dev, staging, or production."
```

If someone enters `deploy_env: prodcution`, the assertion fails immediately. This is especially valuable for variables controlling high-impact actions like production deployments.

### 4.2. Validating Strings: Non-Empty, Length, Format

```yaml
- name: Verify service_name
  ansible.builtin.assert:
    that:
      - "service_name is string"
      - "(service_name | trim | length) >= 3"
      - "(service_name | trim | length) <= 40"
      - "service_name is match('^[a-z][a-z0-9-]*$')"
    fail_msg: "service_name must be 3-40 chars using lowercase letters, digits, or '-'."
```

Here `is match(...)` tests a regular expression. Anchors `^` and `$` enforce full-string matching so partial matches do not slip through. This naming policy is an exercise assumption; real projects should choose character sets and limits matching their target systems.

### 4.3. Validating Booleans

A frequent error when passing variables via CLI:

```yaml
enable_tls: "false"  # String
```

This line **is not the same as**:

```yaml
enable_tls: false    # Boolean
```

Check explicitly:

```yaml
- name: Accept Booleans only
  ansible.builtin.assert:
    that:
      - enable_tls is boolean
    fail_msg: "enable_tls must be a Boolean true/false, not a string."
```

`is boolean` enforces explicit typing from the caller. Never rely on `if enable_tls` alone to validate type; a non-empty string evaluates as truthy in conditional logic even when its text is `"false"`.

### 4.4. Validating Dictionaries and Required Keys

Suppose a service requires configuration:

```yaml
database:
  host: db01.internal.example
  port: 5432
```

Validate in two layers:

```yaml
- name: Confirm database is a mapping
  ansible.builtin.assert:
    that:
      - "database is defined and database is mapping"
    fail_msg: "database must be a dictionary."

- name: Confirm database fields
  ansible.builtin.assert:
    that:
      - "'host' in database"
      - "'port' in database"
      - "database['host'] is string and (database['host'] | length) > 0"
      - "database['port'] is integer and 1 <= database['port'] <= 65535"
    fail_msg: "database requires a non-empty host and valid port."
```

Use `database['host']` rather than `database.host` whenever keys might collide with dictionary methods/attributes. The first task guarantees the variable is a mapping; the second runs only if the first succeeds.

### 4.5. Validating Each Element in a List

Input:

```yaml
allowed_regions:
  - ap-southeast-1
  - ap-southeast-2
```

Assuming you already verified it is a non-empty list, you can assert over each element:

```yaml
- name: Validate each configured region
  ansible.builtin.assert:
    that:
      - "item is string"
      - "item in ['ap-southeast-1', 'ap-southeast-2']"
    fail_msg: "Configured region is not in the allowed list."
  loop: "{{ allowed_regions }}"
  loop_control:
    label: "{{ item }}"
```

Each item is verified individually. For very large lists, logs can grow long; you may aggregate invalid entries where appropriate. Never put secrets into `loop_control.label` or `fail_msg`.

### 4.6. Validating Cross-Field Dependencies

When TLS is enabled, the playbook must also receive a certificate path:

```yaml
- name: Enforce TLS parameter dependency
  ansible.builtin.assert:
    that:
      - enable_tls is boolean
      - >-
        not enable_tls
        or (
          tls_cert_path is defined
          and tls_cert_path is string
          and (tls_cert_path | length) > 0
        )
    fail_msg: "When enable_tls=true, a non-empty tls_cert_path is required."
```

If `enable_tls: false`, no certificate path is required; if `true`, the certificate variable must be defined and a non-empty string. This assertion **does not verify that the certificate file actually exists or is valid**. To check files on managed nodes, use a suitable module (such as `ansible.builtin.stat`) and inspect its return data.

## 5. Complete Hands-on Lab: Validating App Config Before Deployment

This example runs on `localhost`, needs no remote SSH, and modifies no system state. It demonstrates using `pre_tasks` to validate inputs **before operational tasks run**.

### 5.1. Create `validate-app.yml`

```yaml
---
- name: Validate application variables before deployment
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app:
      name: demo-api
      port: 8080
      replicas: 2
      enable_tls: false
      tls_cert_path: null
      regions:
        - ap-southeast-1
        - ap-southeast-2

  pre_tasks:
    - name: Ensure app is defined as mapping
      ansible.builtin.assert:
        that:
          - "app is defined and app is mapping"
        fail_msg: "app must be a mapping containing configuration fields."

    - name: Validate required app fields and types
      ansible.builtin.assert:
        that:
          - "'name' in app and app['name'] is string"
          - "(app['name'] | length) >= 3"
          - "app['name'] is match('^[a-z][a-z0-9-]{2,39}$')"
          - "'port' in app and app['port'] is integer"
          - "1 <= app['port'] <= 65535"
          - "'replicas' in app and app['replicas'] is integer"
          - "1 <= app['replicas'] <= 10"
          - "'enable_tls' in app and app['enable_tls'] is boolean"
          - "'regions' in app and app['regions'] is sequence"
          - "app['regions'] is not string"
          - "app['regions'] is not mapping"
          - "(app['regions'] | length) > 0"
        fail_msg: "app failed name, port, replicas, TLS, or regions constraints."
        success_msg: "All app fields have valid types and values."
        quiet: true

    - name: Validate TLS dependency
      ansible.builtin.assert:
        that:
          - >-
            not app['enable_tls']
            or (
              'tls_cert_path' in app
              and app['tls_cert_path'] is string
              and (app['tls_cert_path'] | length) > 0
            )
        fail_msg: "Enabling TLS requires a non-empty string tls_cert_path."

    - name: Validate allowed regions
      ansible.builtin.assert:
        that:
          - "item is string"
          - "item in ['ap-southeast-1', 'ap-southeast-2']"
        fail_msg: "app.regions contains an unsupported value."
      loop: "{{ app['regions'] }}"
      loop_control:
        label: "{{ item }}"

  tasks:
    - name: Report that validation has passed
      ansible.builtin.debug:
        msg: >-
          app={{ app['name'] }},
          port={{ app['port'] }},
          replicas={{ app['replicas'] }},
          tls={{ app['enable_tls'] }}
```

Key takeaways:

- `pre_tasks` runs before `tasks`, so if any assertion fails, the final report task does not run on that host under default error handling.
- Structural validation of `app` runs first before reading mapping keys.
- Integers, Booleans, strings, and lists are checked for **native data types** before range checks.
- The TLS check illustrates a cross-field constraint: `enable_tls=true` requires `tls_cert_path`.
- The region loop validates each item only after the list passes type and non-empty checks.
- The final `debug` task only displays sample info and does not deploy an application.

### 5.2. Run a Passing Check

```bash
ansible-playbook -i 'localhost,' validate-app.yml --syntax-check
ansible-playbook -i 'localhost,' validate-app.yml
```

The trailing comma in `'localhost,'` specifies an inline host list inventory. The playbook configures `connection: local` and `gather_facts: false`, so no SSH connection is needed.

Shortened sample output:

```text
TASK [Ensure app is defined as mapping] *****************************
ok: [localhost]

TASK [Validate required app fields and types] ***********************
ok: [localhost]

TASK [Validate TLS dependency] **************************************
ok: [localhost]

TASK [Validate allowed regions] *************************************
ok: [localhost] => (item=ap-southeast-1)
ok: [localhost] => (item=ap-southeast-2)

TASK [Report that validation has passed] ****************************
ok: [localhost]

PLAY RECAP **********************************************************
localhost : ok=6 changed=0 unreachable=0 failed=0 skipped=0
```

This output is illustrative: `ok` counts in the recap reflect how callbacks tally looped tasks, so do not use an exact task count as a strict pass criterion. What matters is **zero failed assertions** and that the report task runs only after all constraints pass.

### 5.3. Create Wrong-Typed Input to Test Failing Early

Create `invalid-app.yml`:

```yaml
---
app:
  name: demo-api
  port: "8080"   # Wrong type: string, not integer
  replicas: 2
  enable_tls: false
  tls_cert_path: null
  regions:
    - ap-southeast-1
```

Run:

```bash
ansible-playbook -i 'localhost,' validate-app.yml \
  --extra-vars @invalid-app.yml
```

The `app` variable from `--extra-vars` outranks the play's `vars` and **overrides the practice `app` dictionary**. The `app['port'] is integer` check evaluates to false because the quoted value is a string.

Typical failure:

```text
fatal: [localhost]: FAILED! => {
    "assertion": "'port' in app and app['port'] is integer",
    "evaluated_to": false,
    "msg": "app failed name, port, replicas, TLS, or regions constraints."
}
```

Fix `port: "8080"` back to `port: 8080` and re-run. If the remaining fields are valid, the assertion succeeds.

### 5.4. Try Three More Failure Modes

Modify `invalid-app.yml` one change at a time (keeping other fields valid) to observe:

| Input Change | Violated Constraint | Expected Result |
| --- | --- | --- |
| `port: 70000` | `1 <= port <= 65535` | Port range assertion fails |
| `enable_tls: "false"` | `is boolean` | Boolean type assertion fails |
| `regions: []` | List must be non-empty | List length assertion fails |
| `enable_tls: true` and `tls_cert_path: null` | Enabling TLS requires certificate path | Cross-field assertion fails |
| `regions: [ap-southeast-9]` | Region outside allowlist | Loop assertion fails |

Change only one assumption at a time so you see clearly why each value is rejected. When finished, clean up or update the test input files as needed.

## 6. Why Can Variable Sources Alter Data Types?

Ansible receives variables from many places. Values that print identically on screen can carry different internal types.

### 6.1. YAML Preserves Distinctions Among Strings, Numbers, and Booleans

```yaml
app_port: 8080            # Integer
app_port_as_text: "8080"  # String
enable_tls: false         # Boolean
tls_as_text: "false"      # String
regions:                  # List
  - ap-southeast-1
database:                 # Mapping
  host: db01
  port: 5432
empty_value: null         # None/null
```

When strict typing is required, avoid quoting numeric values just for visual neatness.

### 6.2. `--extra-vars key=value` Typically Creates Strings

Example:

```bash
ansible-playbook -i 'localhost,' validate-app.yml \
  -e 'app_port=8080'
```

`key=value` syntax in extra vars normally passes values as **strings**. Thus `app_port` becomes `"8080"`, failing `is integer`.

To preserve data types, prefer YAML/JSON files:

```bash
ansible-playbook -i 'localhost,' validate-app.yml -e @config.yml
```

With `config.yml`:

```yaml
app_port: 8080
enable_tls: false
```

Variable files let Ansible load typed values using YAML syntax. Passing well-formed JSON/YAML objects directly to `-e` can also preserve types, though shell quoting differs across Bash, PowerShell, and CI environments; variable files are generally easier to review and reuse.

**Precedence:** `--extra-vars` sits near the top of Ansible's variable precedence. A valid variable in `group_vars` can still be overridden by an invalid CLI input. Validation must therefore check the value **after Ansible applies precedence**, at task runtime.

### 6.3. Using `type_debug` to Observe Actual Types

In a test play:

```yaml
- name: Inspect input data types
  ansible.builtin.debug:
    msg:
      - "app_port type={{ app_port | ansible.builtin.type_debug }}"
      - "enable_tls type={{ enable_tls | ansible.builtin.type_debug }}"
```

`ansible.builtin.type_debug` returns the type name Ansible/Jinja2 currently sees. Exact names can vary across versions or special string wrappers (such as unsafe-marked strings), so **never write assertions comparing hardcoded type-name strings**. For correctness checks, use `is integer`, `is string`, `is boolean`, and similar tests.

Never use `debug` to print passwords, private keys, or tokens. Protect sensitive variables with Ansible Vault or a secret manager, govern logging, and apply `no_log: true` on appropriate tasks.

### 6.4. Type Casting Can Mask Bad Inputs

An error-prone pattern:

```yaml
- name: Check port after casting
  ansible.builtin.assert:
    that:
      - "(app_port | int) >= 1"
      - "(app_port | int) <= 65535"
```

If a user accidentally supplies string `"8080"`, casting to an integer lets the assertion pass even though the input broke the type contract. For unconvertible strings, the filter can silently fall back to a default in ways easy to overlook.

When an **input contract requires an integer**, check `app_port is integer` first. Cast only when the input interface itself is explicitly defined as string-based, and validate the string's format before converting. For instance, an OS environment variable always read as a string may need a digit-only regex check before deliberate casting.

Similarly, `default(8080)` helps for optional parameters, yet if `app_port` is **required**, supplying a default hides missing input. Keep a sharp line between required inputs and documented optional defaults.

## 7. `assert` with Inventory, `group_vars`, Roles, and Multiple Hosts

### 7.1. Validating Variables After Per-Host Merging

An organization might organize:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      all.yml
      web.yml
    host_vars/
      web01.yml
```

Suppose `group_vars/web.yml` sets `replica_count: 3`, while `host_vars/web01.yml` sets `replica_count: 20`. If a playbook runs `assert` enforcing a max of 10, the task catches the **effective value on `web01`**.

Use inventory inspection commands:

```bash
ansible-inventory -i inventory/production/hosts.yml --graph
ansible-inventory -i inventory/production/hosts.yml --host web01
```

Then run against a single host first:

```bash
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --limit web01 --check
```

`--check` previews changes for modules that support it. `assert` still evaluates input variables; however, check mode does not fully simulate all modules or external resources.

### 7.2. Placing Checks in `pre_tasks` to Fail Fast

For critical configurations, a clean layout is:

```yaml
---
- name: Validate before changing service configuration
  hosts: web
  gather_facts: false

  pre_tasks:
    - name: Validate service port
      ansible.builtin.assert:
        that:
          - "service_port is defined and service_port is integer"
          - "1 <= service_port <= 65535"
        fail_msg: "service_port must be an integer from 1 to 65535."

  tasks:
    - name: Gather facts after input validation
      ansible.builtin.setup:

    - name: Continue with deployment
      ansible.builtin.debug:
        msg: "Inputs passed; deployment tasks can follow here"
```

This example illustrates check placement. In real plays, ensure variables come from valid sources and avoid side-effecting tasks before validation. If `pre_tasks` needs facts to validate, gather facts intentionally and recognize that gathering requires connecting to managed nodes.

### 7.3. Placing Checks Inside Roles for Consistent Enforcement

When a role is reused across multiple playbooks, `assert` tasks can sit at the top of the role or in an input-validation task file imported before main tasks. Every playbook calling the role then enforces the same configuration contract.

Modern Ansible versions also support **role argument specifications** (such as `meta/argument_specs.yml`) to describe and validate role parameter types and required fields. That mechanism works well for role-level type contracts. `assert` remains valuable for **cross-field or business constraints**, such as "if TLS is enabled, a certificate is required," "ports must not collide," or "replica count is within range."

### 7.4. Multi-Host Considerations

`assert` evaluates conditions within **each host's variable context**. If a play targets 100 hosts, the same expression can pass on some and fail on others due to inventory, group vars, or host vars. One failing host may halt subsequent tasks for itself while other hosts proceed, depending on the play's error-handling policy.

If an input constraint is a **global rule for the whole deployment**, validate before changing any host across the fleet—for example, run a shared-config validation play on `localhost` first before running the deployment play on target groups, while keeping per-host assertions inside the host-targeting play. Never assume all hosts passed validation simply because one host passed `assert`.

## 8. Error Messages, Secrets, and Limits of `assert`

Good error messages help operators fix configuration without exposing sensitive values.

Example:

```yaml
- name: Validate production environment
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env in ['dev', 'staging', 'production']"
    fail_msg: "deploy_env must be dev, staging, or production."
    success_msg: "deploy_env is valid."
```

Never write a `fail_msg` that prints full database connection strings, passwords, API tokens, or private keys. If you must validate a secret, check non-disclosing criteria, manage it via Ansible Vault or a credential store, and apply `no_log: true` appropriately. Note that `no_log` can suppress diagnostic details in logs, so write safe error messages from the start.

**What `assert` cannot do by itself:**

- It does not test connectivity to external services merely by checking a hostname or URL type.
- It does not confirm ports are open or SSH/sudo permissions are valid.
- It does not guarantee a certificate file exists merely because its path is a string.
- It does not verify rendered JSON, YAML, or templates conform to an application schema unless checked separately.
- It does not make a dangerous playbook safe; if placed after mutating tasks, `assert` may fail too late.
- It does not replace role tests, integration tests, `--syntax-check`, or `--check --diff` previews.

Pick the right tool for the job: use `assert` for **variable contracts and logic**, `ansible-inventory` to inspect inventory and host variables, `stat`/`uri`/`wait_for` for runtime resource conditions, and deployment tests to verify live behavior.

## 9. Common Errors and Diagnostics

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `is integer` fails even though `8080` prints | Actual value is the string `"8080"` | Use `type_debug`; inspect YAML quotes and `-e` syntax |
| `is boolean` fails on `"false"` | Author wrote a string instead of a Boolean | Change to unquoted `false` in YAML |
| Assertion reports undefined variable | Misspelled name, missing source, or wrong scope | Check inventory, `group_vars`, `vars_files`, and precedence rules |
| `sequence` passes on a string | Strings are sequences too | Add `is not string` and `is not mapping` |
| Accessing `database['port']` raises undefined | Mapping lacks required key | Verify mapping structure and key presence before accessing |
| Assertion passes yet deployment fails | Incomplete/wrong check or type-only check | Add range, cross-field, and behavioral tests |
| CI variable differs from laptop | Different `--extra-vars`, inventory source, `vars_files`, or version | Check variable sources and precedence; use controlled YAML files |
| Logs expose credentials when assertion fails | Secret printed in `fail_msg`, `debug`, or loop label | Remove sensitive logging; use Vault/credential store and `no_log` |

**Recommended diagnostic workflow:**

1. Identify which variable and condition failed.
2. Check variable sources and precedence, especially `--extra-vars`.
3. Inspect type with `type_debug` for non-sensitive variables.
4. Distinguish structural errors (missing key, wrong type) from business errors (out of range, not in allowlist).
5. Fix the input data at its source, re-run the assertion, and only then proceed with configuration steps.

## 10. Exercises and Self-Check Questions

### Exercise 1: Predict Outcomes

Given:

```yaml
app_port: "443"
replica_count: 0
enable_tls: "false"
deploy_env: production
allowed_regions: ap-southeast-1
```

Suppose the contract requires `app_port` to be integer 1–65535, `replica_count` integer 1–10, `enable_tls` Boolean, `deploy_env` in the allowlist, and `allowed_regions` a non-empty list.

Predict the result:

| Variable | Valid? | Reason |
| --- | --- | --- |
| `app_port` | No | `"443"` is a string, wrong type |
| `replica_count` | No | `0` is outside 1–10 |
| `enable_tls` | No | `"false"` is a string, not Boolean |
| `deploy_env` | Yes | `production` is in the allowlist |
| `allowed_regions` | No | Value is a string, not a list |

Fix the data to:

```yaml
app_port: 443
replica_count: 2
enable_tls: false
deploy_env: production
allowed_regions:
  - ap-southeast-1
```

### Exercise 2: Add a New Constraint

In `validate-app.yml`, add the rule: if `replicas >= 5`, then `enable_tls: true` is required. Reference expression:

```yaml
- name: Require TLS when replicas are high
  ansible.builtin.assert:
    that:
      - "app['replicas'] < 5 or app['enable_tls']"
    fail_msg: "replicas >= 5 requires enable_tls=true."
```

This expression assumes the type-checking tasks for `replicas` and `enable_tls` passed earlier. In your practice, test `replicas: 5` with `enable_tls: false`, then change it to `true` alongside a valid certificate path to observe the outcome.

### Exercise 3: Verify Variable Precedence

In the play defaults set `app.port: 8080`, then pass `-e @invalid-app.yml` with `app.port: "8080"`. Observe the assertion failing. Explain why the play's `vars` value cannot rescue the error: **extra-vars has higher precedence**.

### Self-Check Questions

**1. Can you write `that: ["{{ app_port > 0 }}"]`?**  
Inside `that`, write conditional expressions directly—such as `"app_port > 0"`—without `{{ ... }}` interpolation syntax.

**2. How does `is defined` differ from `is not none`?**  
A variable can be defined with value `null`. `is defined` tests existence; `is not none` tests that the value is not null.

**3. Why check `is integer` before `1 <= port <= 65535`?**  
To reject strings, Booleans, or inappropriate types and prevent meaningless comparisons.

**4. Can `allowed_regions: "ap-southeast-1"` pass `is sequence`?**  
Yes. A string is also a sequence; exclude strings and mappings when a list is required.

**5. Does `ansible.builtin.assert` modify target machines?**  
Evaluating `assert` conditions itself makes no configuration changes. Other tasks in the play can still connect and modify resources, so place validation before them.

**6. Why should you avoid applying `| int` to every input before assertions?**  
It can coerce a wrong-typed value into passing or mask input errors. When the contract requires an integer, validate the native type.

**7. Can you confirm a certificate file exists using only `tls_cert_path is string`?**  
No. That checks only the data type. Use an actual resource check such as `ansible.builtin.stat` where the file must exist.

**8. If one host fails in `pre_tasks`, do the remaining hosts always halt?**  
Not necessarily. By default, failures are tracked per host; halting the whole play depends on settings such as `any_errors_fatal` and execution strategy.

## Official References

- [ansible.builtin.assert module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): `that`, `fail_msg`, `success_msg`, `quiet` parameters and return values.
- [Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` expressions, conditional checks, and Jinja2 syntax.
- [Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable sources, scope, and playbook usage.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): filters such as `type_debug`, `int`, and data manipulation.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence of `--extra-vars` and configuration sources.
- [Role argument validation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html#role-argument-validation): defining role parameter contracts.
- [Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): protecting sensitive variables and data.
