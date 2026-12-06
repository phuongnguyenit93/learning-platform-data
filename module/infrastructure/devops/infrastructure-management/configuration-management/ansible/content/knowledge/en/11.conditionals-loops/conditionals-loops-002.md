# Combining Conditionals and Checking Defined Variables

## Lesson Objectives

In the **Conditionals and Loops** chapter of Ansible, playbooks often run across multiple operating systems, multiple environments, and hosts that do not have identical sets of variables. You need to decide **when a task should run**, while avoiding errors when referencing an undeclared variable.

After this lesson, you can:

- Use `when` to execute tasks based on Jinja2 conditionals, knowing when to write `and`, `or`, `not`, and lists of multiple conditions.
- Distinguish `is defined`, `is undefined`, `null`/`none` values, empty strings, empty lists, and boolean `false`.
- Check optional variables with `default`, safely read nested dictionaries, and avoid evaluating nonexistent attributes.
- Combine `when` and `loop` to process only items meeting a condition; recognize when the `item` variable exists.
- Validate variables coming from inventory, `group_vars`, `host_vars`, facts, `register`, `set_fact`, and `--extra-vars` before using them.
- Write a self-contained practice playbook that runs on the **control node**, compare `ok`/`skipped` tasks, and verify before deploying real playbooks.

This topic is part of the Ansible module for **infrastructure configuration automation**: from inventory, connections, and playbooks to Jinja2 templates, roles/collections, Vault, change checking, and consistent multi-machine operations. Checking variables and conditions enables a playbook to be reused across environments while failing clearly when required data is missing.

## 1. Why Check Variables Before Running a Task?

Suppose the `web` group has two Linux machines. Both need the application, but only one enables an extra metrics endpoint. In the inventory, `metrics_enabled` may be declared on one host and **absent** on the other.

If you write:

```yaml
- name: Show metrics info
  ansible.builtin.debug:
    msg: "Metrics enabled"
  when: metrics_enabled
```

the task can fail because `metrics_enabled` is undefined on the host without that variable. This is a different error from a condition evaluating to `false`.

A safe approach when the variable is **optional** and disabled by default:

```yaml
- name: Show metrics info when enabled
  ansible.builtin.debug:
    msg: "Metrics enabled"
  when: metrics_enabled | default(false) | bool
```

The expression in order:

1. Retrieves `metrics_enabled` if it exists.
2. If the variable is **undefined**, uses `false` via `default(false)`.
3. Intentionally converts to a boolean using `| bool`, then decides whether to run the task.

If you want to clearly distinguish **undeclared** from **declared as disabled**, use `is defined` instead of assigning a default. These two needs are different and must be designed upfront.

## 2. `when` Syntax: Jinja2 Expressions Without `{{ }}`

A simple example:

```yaml
---
- name: Check basic condition
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_env: staging

  tasks:
    - name: Run only in staging
      ansible.builtin.debug:
        msg: "Currently in staging environment"
      when: deploy_env == 'staging'
```

Run from the directory containing `conditions.yml`:

```bash
ansible-playbook -i localhost, conditions.yml
```

For `when`, **write the Jinja2 expression directly**, without wrapping it in `{{ ... }}`. For example:

| Style | Evaluation |
| --- | --- |
| `when: deploy_env == 'staging'` | Correct |
| `when: metrics_enabled \| default(false) \| bool` | Correct |
| `when: "'web' in group_names"` | Correct; quotes wrap the entire YAML expression |
| `when: "{{ deploy_env == 'staging' }}"` | Discouraged; Ansible may warn about Jinja2 braces in conditionals |

Conversely, in template strings or `debug.msg` messages, you still use interpolation syntax:

```yaml
- name: Print value
  ansible.builtin.debug:
    msg: "Environment: {{ deploy_env }}"
  when: deploy_env is defined
```

`when` can be used with state-changing modules such as `package`, `template`, `service`, or `file`, though in practice exercises we favor `debug` and `assert` for safe observation.

## 3. `is defined` and `is undefined`

The two most important tests are:

- `variable is defined`: the variable can be resolved in the current context.
- `variable is undefined`: the variable is not defined in the current context.

Illustrative example:

```yaml
---
- name: Distinguish present and missing variables
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: orders

  tasks:
    - name: App name is declared
      ansible.builtin.debug:
        msg: "Application: {{ app_name }}"
      when: app_name is defined

    - name: Optional endpoint is undeclared
      ansible.builtin.debug:
        msg: "No custom endpoint"
      when: custom_endpoint is undefined
```

In the playbook above, the first task is `ok` because `app_name` is declared in `vars`. The second task is also `ok` because `custom_endpoint` has not been declared. Adding `custom_endpoint` via inventory, play vars, or `-e` will cause the second task to be skipped.

**Remember:** `is defined` checks **variable existence**, not whether its value is valid, non-empty, or enabled.

| YAML Declaration | `is defined` | `is undefined` | Actual Value |
| --- | --- | --- | --- |
| Undeclared `feature_flag` | `false` | `true` | Undefined |
| `feature_flag: false` | `true` | `false` | Boolean false |
| `feature_flag: null` | `true` | `false` | None/null |
| `feature_flag: ""` | `true` | `false` | Empty string |
| `feature_flag: []` | `true` | `false` | Empty list |
| `feature_flag: 0` | `true` | `false` | Number 0 |

A variable declared as `null` is still **defined**. If a task requires a non-null value, you must add `is not none` or an appropriate validation step.

### 3.1. Checking for a Non-Null Value

```yaml
- name: Handle endpoint if declared and not null
  ansible.builtin.debug:
    msg: "Endpoint: {{ custom_endpoint }}"
  when: custom_endpoint is defined and custom_endpoint is not none
```

If `custom_endpoint: ""`, the condition above **is still true** because an empty string is not null. When requiring a non-empty string:

```yaml
- name: Display non-empty endpoint
  ansible.builtin.debug:
    msg: "Endpoint: {{ custom_endpoint }}"
  when: >-
    custom_endpoint is defined
    and custom_endpoint is string
    and (custom_endpoint | trim | length) > 0
```

Checking the type before calling `trim` avoids assuming the input is always a string.

### 3.2. When a Variable Is Required

If a missing variable is a **configuration error**, do not merely skip the task. Use `ansible.builtin.assert`:

```yaml
- name: Require image name to be passed
  ansible.builtin.assert:
    that:
      - image_tag is defined
      - image_tag is not none
      - (image_tag | string | length) > 0
    fail_msg: "A valid image_tag must be provided."
```

`assert` checks the conditions and **fails with a clear error message** if they are not met; this is suitable for required deployment parameters, service names, connection ports, or configuration paths.

## 4. Combining `and`, `or`, `not`, and Multiple Conditions

Ansible uses Jinja2 syntax for conditional expressions.

### 4.1. `and`: All Conditions Must Be True

```yaml
- name: Only execute if right environment and version exists
  ansible.builtin.debug:
    msg: "Valid deployment on staging"
  when: deploy_env == 'staging' and release_version is defined
```

Note evaluation order: Jinja2 uses **short-circuiting** for `and` and `or`. With `and`, when the left side is false, the right side does not need to be evaluated. This is very useful for guarding accesses that might be undefined:

```yaml
- name: Only read version when config exists
  ansible.builtin.debug:
    msg: "Version: {{ app_config.version }}"
  when: app_config is defined and app_config.version is defined
```

If `app_config` does not exist, the second part is not evaluated, avoiding an error from accessing an attribute of an undefined variable.

### 4.2. A `when` List Means AND

Instead of one long line, you can use a list:

```yaml
- name: Apply only when all conditions are met
  ansible.builtin.debug:
    msg: "Can process application"
  when:
    - deploy_env is defined
    - deploy_env in ['dev', 'staging']
    - app_config is defined
```

Conditions in a `when` list are combined with **AND** logic. This style is easy to read when there are multiple independent checks.

### 4.3. `or`: Only One Condition Needs to Be True

```yaml
- name: Run on dev or staging
  ansible.builtin.debug:
    msg: "Non-production environment"
  when: deploy_env in ['dev', 'staging']
```

Or write OR explicitly:

```yaml
- name: Check if either feature is enabled
  ansible.builtin.debug:
    msg: "At least one feature is enabled"
  when: >-
    (feature_api | default(false) | bool)
    or (feature_worker | default(false) | bool)
```

If you intend to write OR logic inside a `when` list, both OR branches must be **within the same expression**. Two separate lines in a list mean AND.

### 4.4. `not` and Parentheses

```yaml
- name: Skip if under maintenance
  ansible.builtin.debug:
    msg: "Not in maintenance mode"
  when: not (maintenance_mode | default(false) | bool)
```

Use parentheses for complex combinations:

```yaml
- name: Process on staging with canary or dev
  ansible.builtin.debug:
    msg: "Allowed to process"
  when: >-
    (deploy_env == 'staging' and (canary_enabled | default(false) | bool))
    or deploy_env == 'dev'
```

Do not confuse `not feature is defined` with a hard-to-read compound condition. When checking that a variable does not exist, write `feature is undefined` directly to express it more clearly.

## 5. `default`: Providing a Fallback Value When a Variable Is Missing

The `default` filter is very useful for **optional variables**:

```yaml
- name: Display retry count
  ansible.builtin.debug:
    msg: "Retries={{ retry_count | default(3) }}"
```

If `retry_count` is undeclared, the result is `3`. If it equals `0`, `default(3)` **does not** replace it by default because `0` is an already-defined value.

Comparison:

| Expression | When is the fallback used? | Suitable for |
| --- | --- | --- |
| `value \| default('fallback')` | When `value` is undefined | Most optional variables |
| `value \| default(false)` | When `value` is undefined | Flags disabled by default |
| `value \| default([])` | When `value` is undefined | Optional lists for loops |
| `value \| default({}, true)` | When undefined **or falsy** | Cases wanting to replace `null`, empty, false, etc. |
| `value is defined` | Provides no fallback | Checking existence only |

The second argument in `default(..., true)` causes falsy values such as `false`, `0`, empty strings, or empty lists to also be replaced. This **can easily erase the intent** of a configuration deliberately turned off. Do not use it indiscriminately with booleans or counts that may legitimately be 0.

### 5.1. Booleans and Type Errors from Extra Vars

A common mistake:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e 'feature_enabled=false'
```

The `key=value` format from `-e` produces the **string** `"false"`, not a boolean false. When using `when: feature_enabled` directly, a non-empty string can be treated as truthy.

To handle flags explicitly:

```yaml
- name: Run only when feature is enabled
  ansible.builtin.debug:
    msg: "Feature enabled"
  when: feature_enabled | default(false) | bool
```

For variables with richer types, pass JSON/YAML to preserve types:

```bash
# JSON: false is a boolean, not a string
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":false}'
```

Do not use `| bool` as a validation mechanism for arbitrary inputs: for strings not recognized as booleans, Ansible versions may emit warnings or behave unexpectedly. If a strict input contract is needed, check the type with `feature_enabled is boolean` and use JSON/YAML.

## 6. Checking Nested Dictionaries Before Reading Attributes

In practice, configuration variables are often dictionaries:

```yaml
app_config:
  name: orders
  deployment:
    strategy: rolling
    replicas: 3
```

Directly referencing a nonexistent key:

```yaml
- name: Example prone to failing if port is missing
  ansible.builtin.debug:
    msg: "{{ app_config.service.port }}"
```

can make the task fail if `app_config`, `service`, or `port` is not defined.

### 6.1. Use Level-by-Level Checks with Short-Circuiting

```yaml
- name: Only print port when full path exists
  ansible.builtin.debug:
    msg: "Port={{ app_config.service.port }}"
  when: >-
    app_config is defined
    and app_config is mapping
    and app_config.service is defined
    and app_config.service is mapping
    and app_config.service.port is defined
    and app_config.service.port is not none
```

Check from outside in, using `and` to avoid trying to read `port` before verifying the parent dictionary exists. When data from an API or extra vars might have the wrong type, `is mapping` helps prevent several access errors.

### 6.2. Use `get` When Only an Optional Key Is Needed

```yaml
- name: Only process if port is declared
  ansible.builtin.debug:
    msg: "Port={{ service_config['port'] }}"
  when: >-
    service_config is defined
    and service_config is mapping
    and 'port' in service_config
```

Or when a fallback value makes sense:

```yaml
- name: Print port or default
  ansible.builtin.debug:
    msg: "Port={{ (service_config | default({})).get('port', 8080) }}"
  when: service_config is undefined or service_config is mapping
```

The type guard prevents errors when `service_config` is defined as a list/string and does not support `.get(...)`.

**Distinction:** `dict.get('port', 8080)` normally only uses the fallback when the key does not exist; if the key has value `null`, the result is still null. When a port is required to be a valid number, validate and fail instead of silently picking a fallback.

### 6.3. Check Type and Value Before Use

For a port that must be within 1–65535:

```yaml
- name: Validate required service_port
  ansible.builtin.assert:
    that:
      - service_port is defined
      - service_port is not none
      - (service_port | string) is match('^[0-9]+$')
      - (service_port | int) >= 1
      - (service_port | int) <= 65535
    fail_msg: "service_port must be an integer 1-65535."
```

The example uses `| string` to support data from INI/JSON/YAML inventories, then casts when comparing. If a target module requires a real integer, pass properly typed JSON/YAML or cast where used. Do not use `| int` on an arbitrary string without validation: invalid input could be converted into an unexpected value.

## 7. Combining `when` with `loop` on Optional Data

In a playbook, a loop may need to process **only certain items** conditionally.

Suppose the input is:

```yaml
components:
  - name: api
    enabled: true
    port: 8080
  - name: metrics
    enabled: false
    port: 9090
  - name: worker
    port: 5672
```

You want to print enabled components that have a valid port.

```yaml
- name: Show enabled components
  ansible.builtin.debug:
    msg: "{{ item.name }} uses port {{ item.port }}"
  loop: "{{ components | default([]) }}"
  loop_control:
    label: "{{ item.name | default('unnamed') }}"
  when: >-
    item.name is defined
    and (item.enabled | default(false) | bool)
    and item.port is defined
```

Result:

- `api`: `ok`, because it has a name, `enabled: true`, and a port.
- `metrics`: `skipped`, because `enabled: false`.
- `worker`: `skipped`, because `enabled` is undeclared and defaults to false.

Ansible evaluates `when` **separately for each item** in `loop`. On each iteration, `item` is the current element. Skipping one item does not stop the entire loop.

### 7.1. Why Use `default([])` on `loop` Itself?

Wrong when `components` might not exist:

```yaml
- name: Example prone to failing when components is undefined
  ansible.builtin.debug:
    var: item
  loop: "{{ components }}"
  when: components is defined
```

**Issue:** Ansible must prepare the iteration list before creating loop iterations to evaluate `when`; a nonexistent `components` variable can cause an error during the `loop` preparation step. Putting `when: components is defined` **does not protect** the `loop` expression that already needs to be evaluated.

Correct for an optional list:

```yaml
- name: Safe loop when list is missing
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ components | default([]) }}"
```

If `components` is an empty list, the task has no items to process. If the variable is defined with the wrong type, such as a string or dictionary when the module expects a list, `default([])` does not automatically turn it into a valid list; validate its type with `assert`.

### 7.2. Distinguishing Data Filtering from Per-Item Skipping

There are two approaches:

| Approach | Example | When appropriate |
| --- | --- | --- |
| `loop` + `when` | `when: item.enabled \| default(false) \| bool` | Condition tied to processing each item |
| Filter list before looping | `selectattr('enabled', 'defined')` | Want to create a pre-filtered input list |

Example selecting only items that have the `enabled` key:

```yaml
- name: List components with enabled declared
  ansible.builtin.debug:
    msg: "{{ item.name | default('unknown') }}"
  loop: "{{ components | default([]) | selectattr('enabled', 'defined') | list }}"
```

The snippet above **only checks whether `enabled` is declared**, not whether its value is on/off. The `metrics` item with `enabled: false` is still included in the result. To select actually enabled components, you must check the boolean separately.

### 7.3. Avoid Accessing Missing Attributes in Logs/Labels

In a loop, `loop_control.label` keeps item display concise. If the list contains an item missing `name`, use:

```yaml
loop_control:
  label: "{{ item.name | default('unnamed') }}"
```

This reduces the risk of log rendering failures when an item lacks a name, but **does not replace** validating required fields. If a missing `name` makes the input data invalid, add a dedicated `assert` task to fail clearly instead of silently skipping.

## 8. Complete Practice Exercise on the Control Node

This example uses only `debug` and `assert`, so it does not require SSH to a managed node. It can run on Linux, macOS, or a suitable Linux environment for Ansible.

Create the file `check-optional.yml`:

```yaml
---
- name: Check conditionals and optional variables
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_env: staging
    app_config:
      name: orders
      deployment:
        version: "1.4.2"
        strategy: rolling

    components:
      - name: api
        enabled: true
        port: 8080
      - name: metrics
        enabled: false
        port: 9090
      - name: worker
        port: 5672

  tasks:
    - name: Confirm deploy_env is defined
      ansible.builtin.assert:
        that:
          - deploy_env is defined
          - deploy_env in ['dev', 'staging', 'production']
        fail_msg: "deploy_env must be dev, staging, or production."

    - name: Print version if declared
      ansible.builtin.debug:
        msg: "Version={{ app_config.deployment.version }}"
      when: >-
        app_config is defined
        and app_config.deployment is defined
        and app_config.deployment.version is defined

    - name: Check whether canary is configured
      ansible.builtin.debug:
        msg: "Canary is not configured yet"
      when: canary_percentage is undefined

    - name: Describe rolling deployment only on staging
      ansible.builtin.debug:
        msg: "Using rolling deployment"
      when:
        - deploy_env == 'staging'
        - app_config.deployment.strategy | default('') == 'rolling'

    - name: Print effective components
      ansible.builtin.debug:
        msg: "{{ item.name }} -> port {{ item.port }}"
      loop: "{{ components | default([]) }}"
      loop_control:
        label: "{{ item.name | default('unnamed') }}"
      when: >-
        item.name is defined
        and (item.enabled | default(false) | bool)
        and item.port is defined

    - name: Validate components is a list
      ansible.builtin.assert:
        that:
          - components is defined
          - components is sequence
          - components is not string
        fail_msg: "components must be a list."

    - name: Print optional flag info
      ansible.builtin.debug:
        msg: "Feature enabled"
      when: feature_enabled | default(false) | bool
```

Run with default data:

```bash
ansible-playbook -i localhost, check-optional.yml
```

Expected logical results:

| Task | Expected Status | Reason |
| --- | --- | --- |
| Confirm `deploy_env` | `ok` | `staging` is in the valid list |
| Print version | `ok` | Dictionary and `version` both exist |
| Canary not configured | `ok` | `canary_percentage` is undeclared |
| Rolling on staging | `ok` | Both conditions are true |
| Component `api` | `ok` | Enabled and has port |
| Component `metrics` | `skipped` | `enabled: false` |
| Component `worker` | `skipped` | Missing `enabled`, defaults to false |
| Validate list structure | `ok` | `components` is a list |
| Print feature flag | `skipped` | `feature_enabled` undefined, defaults to false |

The `debug` and `assert` tasks run as control-node actions; there are no modules changing target machine state here. The example illustrates **conditional logic**, not that SSH, Python on targets, or sudo privileges are configured correctly.

### 8.1. Experiment Passing Variables via `--extra-vars`

Pass an enabled flag:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":true}'
```

The last task will be `ok` and print `Feature enabled`. With:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":false}'
```

that task will be `skipped`.

Try adding `canary_percentage`:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"canary_percentage":10}'
```

The task `Check whether canary is configured` will be skipped because the variable is now defined; this **does not guarantee that 10 is valid** for every canary workflow. If the problem requires a 0–100 range, add a separate `assert`.

### 8.2. Checking When a Variable Is Defined but Invalid

Try:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"deploy_env":"unknown"}'
```

The first `assert` step will fail rather than allowing an arbitrary environment into the playbook. In a real deployment playbook, place validation **before tasks that modify state**.

One note on extra vars: `--extra-vars` has the highest precedence among variable sources, so values from `-e` can override `vars` in the play. That is why even a playbook with valid defaults still needs to validate effective values at runtime.

## 9. Variables from `facts`, `register`, and `set_fact`

Not all variables come from YAML files. Some variables only exist after Ansible executes a specific step.

### 9.1. Operating System Facts

If a playbook sets `gather_facts: false`, do not assume `ansible_facts['os_family']` is already present. You can write a safe condition:

```yaml
- name: Describe Debian operating system only
  ansible.builtin.debug:
    msg: "Debian OS family"
  when: (ansible_facts | default({})).get('os_family', '') == 'Debian'
```

If OS data is **required** for a package management task, enable `gather_facts: true` or call `ansible.builtin.setup` first, then validate the needed fact. Do not default to one OS and proceed with changes if the fact is absent.

Example adapting tasks by operating system:

```yaml
- name: Run only on Debian family
  ansible.builtin.debug:
    msg: "Will use Debian-appropriate modules"
  when:
    - ansible_facts is defined
    - "'os_family' in ansible_facts"
    - ansible_facts['os_family'] == 'Debian'
```

This example only prints a description; in real playbooks, package modules or specialized roles depend on accurate facts and managed-node compatibility.

### 9.2. `register` May Exist Even When the Task Was Skipped

A `register` task saves the result:

```yaml
- name: Check kernel if requested
  ansible.builtin.command: uname -s
  register: kernel_probe
  changed_when: false
  when: run_kernel_probe | default(false) | bool

- name: Print kernel if command actually ran
  ansible.builtin.debug:
    msg: "{{ kernel_probe.stdout }}"
  when: >-
    kernel_probe is defined
    and not (kernel_probe.skipped | default(false))
    and kernel_probe.stdout is defined
```

This example targets POSIX managed nodes that have the `uname` command. When the first task is `skipped`, the `kernel_probe` variable **may still exist** with metadata such as `skipped: true`, but without `stdout`. Therefore, **`kernel_probe is defined` is not enough** to access `kernel_probe.stdout`.

When you need to distinguish a successful task, you can also check `kernel_probe is succeeded` in the appropriate context. Do not use `stdout` from a command that did not run or failed without checking its status.

### 9.3. `set_fact` Is Only Available After Being Created

```yaml
- name: Create computed variable if condition holds
  ansible.builtin.set_fact:
    selected_port: "{{ app_port | int }}"
  when: app_port is defined

- name: Print port if assigned
  ansible.builtin.debug:
    msg: "Port={{ selected_port }}"
  when: selected_port is defined
```

If `app_port` does not exist, the `set_fact` task is skipped and `selected_port` may remain undefined. The next task safely skips thanks to `is defined`.

If `selected_port` must exist for a deployment step, use `assert` to fail instead of skipping. When multiple variable sources share the same name, remember `--extra-vars` can override variables created by `set_fact`; choose distinct computed variable names if you need to avoid collisions.

## 10. Conditionals on `block`, `import`, and `include`

Related tasks can be placed inside a `block` to share a condition:

```yaml
- name: Optional task group when feature is enabled
  when: feature_enabled | default(false) | bool
  block:
    - name: First step
      ansible.builtin.debug:
        msg: "Step 1"

    - name: Second step
      ansible.builtin.debug:
        msg: "Step 2"
```

A condition on a `block` applies to the tasks inside the block. It does not turn `block` into a separate module; each task still evaluates the condition appropriately.

**Important distinction when reusing task files:**

- `import_tasks` is a **static import**. A `when` condition placed on an import can be **inherited by each imported task**, so if tasks inside alter the condition's value, later tasks may be skipped.
- `include_tasks` is a **dynamic include**. A `when` condition on an include decides whether to include the file at that moment; it does not automatically apply as a repeated condition to each child task after inclusion.

Structural example:

```yaml
- name: Include task group if configured
  ansible.builtin.include_tasks: optional-tasks.yml
  when: optional_config is defined
```

If `optional-tasks.yml` contains references to other nested variables, continue checking variables inside the corresponding tasks. Do not treat a condition on an include as automatic protection for every expression in that file.

Note on import/include: variable scope, condition inheritance, and execution order are important factors when organizing roles and collections; test the logic with simple tasks before mixing it into real deployment workflows.

## 11. Conditional Design Rules for Maintainable Playbooks

A clear playbook typically categorizes variables into **required** or **optional** before writing conditions.

| Case | Preferred Style | Reason |
| --- | --- | --- |
| Required variable | `assert: that: - release_version is defined` | Fails early and clearly |
| Optional feature flag | `when: feature_enabled \| default(false) \| bool` | Disabled by default when missing |
| Optional dictionary field | `when: config is defined and config.port is defined` | Avoids referencing undefined |
| Potentially undeclared list | `loop: "{{ items \| default([]) }}"` | Loop receives empty list when missing |
| Process only enabled items | `when: item.enabled \| default(false) \| bool` | Per-item condition |
| Multiple simultaneous conditions | `when` list or `and` | Readable and testable |
| Either of two conditions suffices | `or` within one expression | Avoids mistaking `when` list for OR |
| Need OS fact | Gather facts then check key presence | Avoids guessing when facts are absent |
| Variable may be false/null/empty | Combine `is defined` with value/type checks | Existence does not mean valid |

Some operational principles:

1. **Place validation right before using variables.** When tasks are long or have many data sources, an `assert` at the start of the play can be combined with task-level checks if variables are created later.
2. **Use `default` for optional values; use `assert` for required values.** If missing config can cause a wrong deployment, silently skipping a task is hard to detect.
3. **Preserve proper data types.** JSON/YAML can pass true booleans/numbers/lists, whereas `key=value` from `-e` usually produces strings.
4. **Do not evaluate child attributes before checking the parent.** For nested data, use `and`, `is mapping`, or `get` as appropriate.
5. **Do not treat check mode as full validation.** `--check`/`--diff` helps preview changes, but does not replace proper conditionals, validation, and environment testing.
6. **Avoid printing secrets in conditional output.** Use Ansible Vault or a secrets management system; for tasks handling sensitive data, consider `no_log: true` and do not dump all of `hostvars`.

## 12. Common Errors and Diagnosis

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `'feature_enabled' is undefined` | Directly referencing an optional variable | Use `is defined` or `default(false)` |
| `'dict object' has no attribute 'port'` | Missing key in dictionary | Check level by level or use `get` |
| `when: "{{ condition }}"` shows warning | Unnecessary Jinja2 braces | Write the expression directly |
| `when` has two lines, yet task never runs | `when` list combines with AND | Use `or` inside one expression if either suffices |
| `when: flag` runs even though `false` was passed | `flag` is a non-empty string from `-e key=value` | Pass JSON/YAML boolean; use `\| bool` where appropriate |
| `is defined` is true, yet task fails using var | Variable declared as `null`, empty, or wrong type | Add `is not none`, `is mapping`, `is string`, validation |
| Loop fails despite `when: items is defined` | `loop` expression must be evaluated before `when` | `loop: "{{ items \| default([]) }}"` |
| Loop skips everything when `enabled` is missing | Optional flag defaults to false | Review policy: should missing default to off or fail? |
| `register is defined` yet no `stdout` | Source task was skipped | Check `skipped`/`stdout is defined` before accessing |
| Missing OS facts | `gather_facts: false` or setup not run | Gather facts and check required keys |
| Dictionary lacks expected value | Higher-precedence variable source overrides it | Check variable precedence and effective value at task |
| Added `--check`, yet diagnostic task did not run | Module has its own check-mode behavior | Read module docs; do not use check mode as sole test |

Diagnostic approach:

1. Check **variable name and source**: inventory, play vars, host vars, role defaults, `register`, `set_fact`, extra vars.
2. Determine **effective data type and value at the task** using `type_debug` or controlled `debug`, only on non-sensitive variables.
3. Break long expressions into **existence → type → value** checks, testing with `assert` or `debug`.
4. For loops, verify the `loop` expression before inspecting per-item `when` logic.
5. Use `--list-hosts` and run on an appropriate single host/lab before expanding state-changing tasks.

## 13. Self-Practice Exercises

### Exercise 1: Predict the State

Given these variables:

```yaml
feature_enabled: false
retry_count: 0
app_config:
  name: orders
  port: null
components: []
```

Predict the outcome:

| Expression | Expected True/False | Explanation |
| --- | --- | --- |
| `feature_enabled is defined` | True | Boolean false is still a declared variable |
| `feature_enabled is undefined` | False | The variable exists |
| `retry_count \| default(3) == 0` | True | `default(3)` does not replace 0 |
| `app_config.port is defined` | True | Key exists, even though value is null |
| `app_config.port is not none` | False | Value is null |
| `components \| length == 0` | True | Empty list |
| `missing_var \| default(false) \| bool` | False | Undefined is replaced with false |

Try replacing values with `null`, `""`, `true`, or string `"false"` and explain the differences.

### Exercise 2: Loop with Optional Variables

Modify `components` in `check-optional.yml`:

1. Add a `gateway` component with `enabled: true` and `port: 8088`.
2. Add a `cache` component without `enabled`.
3. Change `metrics.enabled` to `true`.
4. Re-run the playbook and predict which items are `ok` or `skipped`.
5. Remove the `components` declaration completely from the playbook and observe the loop task (if this variable does not come from another source, `default([])` gives an empty list). Adjust the `assert` step if you intentionally allow an absent list.

### Exercise 3: Safely Requiring Configuration

Write a condition so a task runs only when:

- `deploy_env` is defined and equals `production`;
- `release_version` is a non-empty string;
- `approval_granted` is boolean true, defaulting to false if undefined.

Reference solution:

```yaml
- name: Validate production inputs
  ansible.builtin.assert:
    that:
      - deploy_env is defined
      - deploy_env == 'production'
      - release_version is defined
      - release_version is string
      - (release_version | trim | length) > 0
      - approval_granted is defined
      - approval_granted is boolean
      - approval_granted
    fail_msg: "Missing production deployment conditions."
```

The example chooses a policy **requiring a boolean approval variable**, so a missing variable causes a failure. If you want to default to false while allowing the task to skip instead of fail, use `when: approval_granted | default(false) | bool` and separate required validation into another task. These are **two different business requirements**.

### Self-Check Questions

1. How does `when: feature is defined` differ from `when: feature | default(false) | bool`?
2. When a variable is declared as `null`, what does `is defined` return?
3. Why can `default(false, true)` cause confusion if `false` is an intentionally configured value?
4. Why is a list of multiple `when` conditions equivalent to AND rather than OR?
5. When should you use `assert` instead of `when` to detect a missing variable?
6. Why is `when: items is defined` insufficient to guard a `loop: "{{ items }}"`?
7. With nested dictionaries, how do you avoid accessing a child key when the parent key does not exist?
8. Why can a `register` variable exist even when the source task was skipped?
9. What can happen when using `when: flag` with the string `"false"` from extra vars?
10. When multiple hosts share a playbook, how do checking conditions and input data help prevent deployment errors?

**Completion criteria:** You can read `when` expressions, distinguish undefined/null/false/empty, safely combine conditionals with loops, and proactively validate required variables before a playbook modifies real configuration.

## References

- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Filters: providing default values](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.debug](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
