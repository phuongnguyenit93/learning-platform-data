# Handling `undefined`, `default`, `mandatory`, and `omit` in Ansible Jinja2

An Ansible playbook is often reused across many host groups, environments, and roles. In a test environment, some variables may not be configured; in production, certain variables must be strictly required. If every missing variable caused the playbook to fail, reuse would be difficult. If every missing variable were silently replaced with a fallback value, the playbook might apply an unintended configuration.

Jinja2 and Ansible provide four concepts to distinguish: **undefined values (`undefined`)**, the **`default`** filter for supplying fallback values, the **`mandatory`** filter for requiring a variable to be declared, and the special **`omit`** value for omitting an optional module parameter. Choosing the right mechanism keeps playbooks, roles, and templates clear, reduces errors across multi-host automation, and avoids passing invalid values to modules.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish an `undefined` variable from `null`, an empty string, `false`, and `0`.
- Inspect variables using the Jinja2 tests `is defined`, `is undefined`, and `is none`.
- Use `default(value)` and `default(value, true)` with accurate semantics.
- Use `mandatory` to fail when a required variable has not been provided, while also validating value correctness.
- Use `default(omit)` to drop undeclared module parameters while preserving valid values like `false` or `0`.
- Apply these mechanisms across inventory, playbooks, roles, Jinja2 variables, and a hands-on localhost lab.

## 1. Understanding `undefined` Precisely: A Variable with No Defined Value

Suppose a play defines these variables:

```yaml
vars:
  app_name: "catalog"
  replicas: 0
  enabled: false
  description: ""
  service_owner: null
```

If no variable source declares `deploy_region`, then `deploy_region` is **undefined**. Conversely, all five variables in the example are **defined**, even though they hold `0`, `false`, `""`, or `null`.

| State | Example | `is defined` | `is none` | Meaning |
| --- | --- | --- | --- | --- |
| Undefined | `deploy_region` does not appear in any variable source | `false` | Do not test directly before confirming existence | Has no defined value. |
| Null | `service_owner: null` | `true` | `true` | Variable exists and carries a null value. |
| Empty string | `description: ""` | `true` | `false` | Variable exists and is a zero-length string. |
| Boolean false | `enabled: false` | `true` | `false` | Variable exists and holds boolean `false`. |
| Number 0 | `replicas: 0` | `true` | `false` | Variable exists and holds number `0`. |
| Regular string | `app_name: "catalog"` | `true` | `false` | Variable exists and has content. |

In a standard Ansible configuration, referencing an undefined variable in an expression that needs a value raises a templating error. However, checks like `is defined` and the `default` filter are specifically built to handle this situation. Ansible's behavior on undefined variables can also be affected by settings and `ansible-core` versions; do not rely on a configuration that ignores undefined variables to hide logic bugs.

### 1.1. Use Tests Before Reading Optional Data

```yaml
tasks:
  - name: Check whether variables exist
    ansible.builtin.debug:
      msg:
        - "deploy_region is defined: {{ deploy_region is defined }}"
        - "service_owner is null: {{ service_owner is none }}"
        - "description is empty: {{ description == '' }}"
```

`is defined` is a Jinja2 test returning a boolean. When checking an optional variable that may be null, combine conditions:

```yaml
- name: Print owner if defined and not null
  ansible.builtin.debug:
    msg: "Owner: {{ service_owner }}"
  when:
    - service_owner is defined
    - service_owner is not none
```

In `when`, conditional expressions are written **without wrapping the entire expression in `{{ ... }}`**. When a variable might not exist, avoid directly accessing `variable.attribute` without `default` or an existence check.

### 1.2. Undefined Can Occur at Multiple Levels

```yaml
vars:
  application:
    name: catalog
    database:
      host: db.internal
```

`application` exists, yet `application.database.port` can still be undefined. Likewise, `application.metrics` may not exist, and `application` itself may be absent in another playbook.

In modern Ansible, you can place `default` at the end of a chain accessing undefined attributes:

```yaml
- name: Get database port if missing
  ansible.builtin.debug:
    msg: "{{ application.database.port | default(5432) }}"
```

The result is `5432` if `port` is undeclared. However, if an intermediate level is set to **null or an incompatible type**, nested access may fail to behave as expected. For API payloads or complex optional structures, checking `is mapping` and using safe access expressions is easier to maintain.

## 2. `default`: Supplying a Fallback Value for Undefined Variables

Jinja2's `default` filter takes a fallback value. When the input is undefined, it returns the fallback; when the input is defined, it keeps the input unchanged.

```yaml
vars:
  app_name: "catalog"
  app_port: 8080
tasks:
  - name: Use default values
    ansible.builtin.debug:
      msg:
        - "{{ app_name | default('unnamed-app') }}"
        - "{{ app_port | default(80) }}"
        - "{{ deploy_region | default('lab') }}"
```

Here, `app_name` remains `catalog`, `app_port` remains `8080`, and `deploy_region` takes `lab` if undefined. Some data types may be rendered as strings when placed into `msg`; distinguish the underlying variable value from its display representation.

In Ansible, you can write the short name `default` or the FQCN `ansible.builtin.default`. For example:

```yaml
msg: "{{ deploy_region | ansible.builtin.default('lab') }}"
```

For default configuration values shared across many tasks in a role, declare them in **role defaults** and override as needed; inline `default` in expressions fits localized fallbacks better.

### 2.1. `default(value)` Preserves `false`, `0`, `""`, and `null`

```yaml
vars:
  feature_enabled: false
  replica_count: 0
  suffix: ""
  selected_owner: null
tasks:
  - name: Check standard default behavior
    ansible.builtin.debug:
      msg:
        - "enabled={{ feature_enabled | default(true) }}"
        - "replicas={{ replica_count | default(3) }}"
        - "suffix={{ suffix | default('-default') }}"
        - "owner-is-none={{ (selected_owner | default('deploy')) is none }}"
```

Expected output: `feature_enabled` stays `false`, `replica_count` stays `0`, `suffix` stays empty, and `selected_owner` stays null. **`null` is not `undefined`.** This distinction is crucial when configuring servers or service toggles.

### 2.2. Second Argument `true`: Replacing Falsey Values Too

```jinja2
{{ suffix | default('-default', true) }}
{{ feature_enabled | default(true, true) }}
{{ replica_count | default(3, true) }}
```

When the second argument is `true`, `default` also replaces values considered falsey, including `false`, `0`, empty strings, null, and empty collections. This behavior is **intentional** and useful when an empty string truly means missing data (for example, from an environment variable).

| Input Value | `default('X')` | `default('X', true)` |
| --- | --- | --- |
| Undefined | `'X'` | `'X'` |
| `null` | `null` | `'X'` |
| `""` | `""` | `'X'` |
| `false` | `false` | `'X'` |
| `0` | `0` | `'X'` |
| `[]` | `[]` | `'X'` |
| `'false'` (non-empty string) | `'false'` | `'false'` |
| `'lab'` | `'lab'` | `'lab'` |

**Do not use `default(..., true)` indiscriminately.** If `replica_count: 0` intentionally disables all replicas or `feature_enabled: false` disables a feature, falsey replacement turns valid configuration into something else.

When you want to replace **null while keeping** `0` and `false`, write an explicit conditional expression:

```jinja2
{{ selected_owner if (selected_owner is defined and selected_owner is not none) else 'deploy' }}
```

Or when a dictionary definitely exists, use its `get` method for missing keys:

```jinja2
{{ application.get('port', 8080) }}
```

Note that `dict.get('port', 8080)` returns `null` if key `port` **is present with a null value**; `get`'s fallback applies only when the key is absent.

### 2.3. `default` Does Not Replace Type Checking

Values passed via `--extra-vars` in `key=value` form are strings:

```bash
ansible-playbook -i 'localhost,' demo.yml -e 'replica_count=0'
```

If the playbook expects an integer, perform type checking or conversion where the value is used (e.g., `replica_count | int` after validating input). `default(3)` does not turn the string `"0"` into the integer `0`. Conversely, passing `-e '{"replica_count":0}'` preserves JSON types on shells that support this quoting.

## 3. `mandatory`: Requiring a Variable to Be Declared

In some workflows, missing configuration should be a **clear failure**. For instance, a deployment pipeline needs `deployment_region`; guessing a default region could target the wrong environment.

```yaml
- name: Confirm mandatory region
  ansible.builtin.debug:
    msg: "Region: {{ deployment_region | mandatory }}"
```

If `deployment_region` is undefined, `mandatory` raises a templating error. If the variable is defined, `mandatory` returns **that value unchanged**.

Current Ansible versions also support custom error messages:

```yaml
- name: Require region selection
  ansible.builtin.debug:
    msg: "{{ deployment_region | ansible.builtin.mandatory(msg='deployment_region must be declared before running') }}"
```

Use `mandatory` when a missing variable is a configuration mistake that should fail early. By default, Ansible already tends to fail on directly accessed undefined variables; `mandatory` explicitly documents the **required intent** and preserves the check even if the environment's undefined-variable policy changes.

### 3.1. `mandatory` Only Checks Undefined, Not Validity

Important note: all of these declarations count as **defined**:

```yaml
deployment_region: ""
optional_uid: 0
feature_enabled: false
service_owner: null
```

With `deployment_region | mandatory`, an empty string still passes this filter alone; `service_owner: null` is also not undefined. When a value must be a non-empty string, a non-empty list, or a number within bounds, add business validation with `ansible.builtin.assert`:

```yaml
- name: Check that region has a valid value
  ansible.builtin.assert:
    that:
      - deployment_region is defined
      - deployment_region is string
      - deployment_region | length > 0
    fail_msg: "deployment_region must be a non-empty string"
```

When `deployment_region` does not exist, the assertion group fails; to prevent errors in subsequent conditions within complex playbooks, check `is defined` first or structure short-circuiting conditions properly.

For secrets such as tokens or passwords, they may need to be mandatory, yet never print their values in `debug` or error messages. Manage them with Ansible Vault or your organization's secret store and apply `no_log: true` on tasks at risk of exposing sensitive data.

### 3.2. `undef(hint=...)` for Intentionally Unset Requirements

Since Ansible Core 2.12, the `undef()` function lets you represent an **intentionally undefined** value along with a hint shown when using an undefined variable triggers an error:

```yaml
vars:
  deployment_region: "{{ undef(hint='deployment_region must be provided for this environment') }}"
```

This can be useful when designing role defaults that require a higher-precedence source to supply a value. However, variable scope and Ansible precedence rules matter: another declaration must actually outrank that default to override the undefined marker. **Do not treat `undef()` as a plain string** or a substitute for data validation.

## 4. `omit`: Dropping a Module Parameter Entirely When Data Is Absent

In many Ansible modules, **omitting a parameter** means something different from passing `null`, `false`, `0`, or an empty string. Omitting a parameter typically lets the module or underlying system apply its own built-in default.

Ansible provides the special `omit` variable for this. The most common pattern is **`default(omit)` on an optional module parameter**.

```yaml
- name: Create application directory with optional mode
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "{{ directory_mode | default(omit) }}"
```

If `directory_mode` is undefined, Ansible **does not pass the `mode` parameter** to the `file` module. The module applies its own and the OS's default behavior for an omitted parameter. If `directory_mode: "0750"` is defined, `mode` is passed with that value.

This example creates a directory or adjusts attributes on real hosts; run it only in authorized environments. Do not rely on omitting `mode` when operational policy mandates exact file permissions: in that case, declare an explicit value.

### 4.1. `omit` vs. `null` vs. Fixed `default`

| Expression for `mode` Parameter | When `directory_mode` Is Undefined | Meaning |
| --- | --- | --- |
| `"{{ directory_mode | default('0755') }}"` | Passes `mode='0755'` | Applies a fallback chosen by the playbook. |
| `"{{ directory_mode | default(omit) }}"` | Does not pass `mode` | Lets the module decide per its own rules. |
| `"{{ directory_mode | default(None) }}"` | Passes null/None if accepted by the module | Differs from omitting; may fail or have module-specific semantics. |
| `mode: null` | Explicitly passes null | Not a general way to "omit a parameter". |

Practical consequence: if a module parameter defaults dynamically based on the module or target device, `omit` preserves that default behavior. Conversely, `default('value')` locks in a playbook-level choice even if the module would have chosen differently.

### 4.2. When `false`, `0`, and Empty Strings Are Valid Values

```yaml
- name: Run module with optional boolean parameter
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example-app/app.conf
    force: "{{ overwrite_enabled | default(omit) }}"
```

If `overwrite_enabled: false`, `default(omit)` **keeps `false`**, so the module receives `force: false`. Replacing it with `default(omit, true)` treats `false` as falsey and drops the parameter, potentially causing the module to use an unintended default.

This `copy` example modifies a target host and requires `files/app.conf`; it illustrates parameter-passing semantics, not a non-destructive lab task.

### 4.3. Omitting a Parameter When the Variable Is `null`

`default(omit)` only omits the parameter when the input is undefined. If the variable is defined as `null`, it **does not automatically become `omit`**. When null means "leave unconfigured", write an explicit conditional:

```yaml
- name: Create directory with optional or null mode
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "{{ directory_mode if (directory_mode is defined and directory_mode is not none) else omit }}"
```

This preserves valid values like `"0750"` without relying on broad falsey matching. If a parameter expects a specific permission string format, validate it before use; values like `0` or `false` are not valid for every module.

### 4.4. Avoid Chaining Incompatible Filters After `omit`

Error-prone pattern:

```jinja2
{{ raw_uid | default(omit) | int }}
```

When `raw_uid` is undefined, `omit` is an internal Ansible sentinel value, not an ordinary value you can cast to an integer. Depending on the filter chain, this can produce unintended conversions or fail the task.

Instead of casting after `omit`, **convert only when the variable actually exists**:

```jinja2
{{ (raw_uid | int) if (raw_uid is defined and raw_uid is not none) else omit }}
```

If `raw_uid=0` is a valid UID, the expression still preserves `0`. When inputs might be invalid strings, validate format or type before casting to avoid silent bad conversions.

Ansible documentation also mentions `default(None) | some_filter or omit` in **certain** filter chains, though the outcome depends on the exact filter and how it treats null or falsey results. Do not assume this is a universal rule: a filter returning a valid `0`, `false`, or `""` would be discarded by `or omit`. An explicit `if ... else omit` expression is easier to reason about.

### 4.5. Scope of `omit`

`omit` is specially handled by Ansible when assembling **module/action arguments**. It is not a general Jinja2 directive that deletes lines in arbitrary text documents.

For example, putting `{{ something | default(omit) }}` inside a template file does not cause Jinja2 to remove that line. To omit a line in a template, use `{% if something is defined %}...{% endif %}` or build the content accordingly. Likewise, do not print `omit` via `debug` to verify behavior; it may display an internal marker string with no operational meaning.

## 5. Choosing `default`, `mandatory`, or `omit` in Real Scenarios

The three mechanisms resolve different design decisions:

| Scenario | Recommended Expression | Reason |
| --- | --- | --- |
| Environment name allowed to default to `lab` | `environment | default('lab')` | Uses a playbook-chosen fallback when missing. |
| Replica count where `0` is valid | `replicas | default(1)` | Does not overwrite valid `0`. |
| Empty environment string must fall back to `lab` | `environment | default('lab', true)` | Intentionally treats empty/falsey strings as missing. |
| Deployment region must never be guessed | `deployment_region | mandatory` | Fails when undeclared. |
| Region must be non-empty and in an allowed list | `mandatory` combined with `assert` | Checks both presence and validity. |
| Module accepts optional `owner` parameter | `owner: "{{ selected_owner | default(omit) }}"` | Does not send parameter when undeclared. |
| `selected_owner: null` means omit parameter | `selected_owner if ... else omit` | Separates null from undefined cleanly. |
| Hide an optional line in a config template | `{% if ... %}` | `omit` does not strip template lines. |

A clean role design declares **stable defaults** in `defaults/main.yml`, uses `mandatory` for variables governing environment selection or deployment identity, and uses `omit` for truly optional module parameters. When a variable has multiple sources (inventory, `group_vars`, `host_vars`, `vars`, `-e`), account for precedence because a variable may already be defined by another source even if you do not see it in the current play.

### 5.1. Do Not Mask Configuration Mistakes with Fallbacks

For example, a playbook uses `inventory_region | default('ap-southeast-1')` to query a dynamic inventory. If a production pipeline forgets to pass the region, the playbook may still run with the default region and target the wrong servers. Here, `mandatory` or an `assert` task is much safer.

By contrast, a log display option or descriptive task label can safely use `default` without creating scope risk. The key question is **whether a missing value may safely be substituted**; if so, decide whether to supply a fixed value or let the module choose.

### 5.2. Minimize Sensitive Details in Error Messages

```yaml
- name: Verify token is provided
  ansible.builtin.assert:
    that:
      - app_api_token is defined
      - app_api_token is not none
    fail_msg: "app_api_token is not configured for this environment"
  no_log: true
```

This illustrates checking **presence**; to verify the token is non-empty or well-formed, add checks matching your data source. Never put real tokens into YAML, CLI `-e token=...`, `debug`, or error messages. Use Ansible Vault or an approved secrets distribution mechanism and consider `no_log` on tasks handling sensitive values.

## 6. Hands-On Lab on `localhost`: Observing Undefined and Fallbacks

This lab uses only `debug`, `assert`, and the read-only identity command `id -un`. It runs on a **Linux/macOS control node or POSIX environment** with `ansible-core`; it requires no SSH to other hosts and intentionally makes no system configuration changes. It still requires a working Python environment and `id` command.

### Step 1 — Create a Self-Contained Playbook

```bash
mkdir -p ~/ansible-undefined-lab
cd ~/ansible-undefined-lab

cat > undefined-lab.yml <<'EOF'
---
- name: Observe undefined default mandatory and omit
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_name: "catalog"
    replicas: 0
    feature_enabled: false
    description: ""
    optional_owner: null
    deployment_region: "lab"
  tasks:
    - name: Observe standard default behavior
      ansible.builtin.debug:
        msg:
          - "name={{ app_name | default('no-name') }}"
          - "missing={{ missing_label | default('fallback') }}"
          - "replicas={{ replicas | default(3) }}"
          - "enabled={{ feature_enabled | default(true) }}"
          - "description={{ description | default('fallback') }}"

    - name: Observe falsey value replacement
      ansible.builtin.debug:
        msg:
          - "replicas-falsey={{ replicas | default(3, true) }}"
          - "enabled-falsey={{ feature_enabled | default(true, true) }}"
          - "description-falsey={{ description | default('fallback', true) }}"

    - name: Verify difference between undefined and null
      ansible.builtin.assert:
        that:
          - missing_label is undefined
          - optional_owner is defined
          - optional_owner is none
          - replicas == 0
          - feature_enabled is sameas false
          - (description | default('fallback')) == ''
          - (description | default('fallback', true)) == 'fallback'

    - name: Check mandatory region variable
      ansible.builtin.debug:
        msg: "Region={{ deployment_region | mandatory }}"

    - name: Run read-only command with optional working directory
      ansible.builtin.command:
        argv:
          - id
          - -un
        chdir: "{{ optional_workdir | default(omit) }}"
      register: current_account
      changed_when: false

    - name: Display execution identity
      ansible.builtin.debug:
        msg: "Run as={{ current_account.stdout }}"
EOF
```

`optional_workdir` is **not declared** in this file. Because of `chdir: "{{ optional_workdir | default(omit) }}"`, Ansible omits the `chdir` parameter when calling `command`; `id -un` still runs. `changed_when: false` is appropriate because the command only reads identity.

### Step 2 — Check Syntax and Run

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml --syntax-check
ansible-playbook -i 'localhost,' undefined-lab.yml
```

With the file unmodified, expected results:

- `missing_label` displays the fallback value `fallback`.
- `replicas | default(3)` preserves `0`, whereas `default(3, true)` returns `3`.
- `feature_enabled | default(true)` preserves `false`, whereas `default(true, true)` returns `true`.
- `description | default('fallback')` stays an empty string, whereas adding `true` turns it into `fallback`.
- All `assert` conditions pass and `deployment_region | mandatory` returns `lab`.
- The `command` task runs without requiring `optional_workdir`; in `PLAY RECAP`, it does not report `changed` due to `changed_when: false`.

### Step 3 — Supply the Optional Module Parameter

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml -e 'optional_workdir=/tmp'
```

Now `optional_workdir` is defined, so the module receives `chdir: /tmp`. On a compatible POSIX system, `id -un` still succeeds. This test illustrates the difference between **omitting `chdir`** and **passing a concrete directory**.

### Step 4 — Observe `mandatory` When a Variable Is Missing

In the lab file, temporarily remove `deployment_region: "lab"` and re-run:

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml
```

Task `Check mandatory region variable` is expected to fail because `deployment_region` is undefined; this is an intentional failure. Restore `deployment_region: "lab"` to reset the lab. If the same variable is supplied by another higher-precedence source, such as `-e 'deployment_region=staging'`, `mandatory` treats the variable as defined and succeeds.

### Step 5 — Compare `null` with `undefined`

Change `optional_owner: null` to a string, such as `optional_owner: "deploy"`, and watch `optional_owner is none` fail. Next, remove the `optional_owner` key entirely; `optional_owner is defined` will fail. Restore `null` after practicing.

**Do not use `debug` to print real secrets** or use `default(omit)` in a message string to guess whether a module received a parameter; neither verifies the actual semantics of `omit`.

## 7. Troubleshooting Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `'variable' is undefined` | Variable undeclared, misspelled, or out of scope. | Check inventory/vars sources, use `is defined`; pick `default` only if substitution is truly safe. |
| `default(...)` does not replace `null` | Null is a defined value. | Check `is none` or consider second argument `true` if all falsey values should be replaced. |
| `replicas: 0` changed to `3` | Used `default(3, true)` when `0` is valid. | Use `default(3)` or target only the specific condition. |
| `feature_enabled: false` changed to `true` | Used falsey fallback. | Do not use `default(true, true)` when `false` is a valid setting. |
| `mandatory` does not fail on `""` or `null` | Filter checks undefined, not non-empty strings or schema. | Use `assert` to validate valid values. |
| Module parameter still receives `null` instead of being omitted | Variable is defined as `null`, so `default(omit)` does not trigger. | Use an expression checking `is none` and returning `omit` when appropriate. |
| `false` or `0` parameter gets omitted | Uncontrolled use of `default(omit, true)` or `or omit`. | Keep `default(omit)`; use an explicit `is defined` condition. |
| Error when adding `\| int` after `default(omit)` | Special `omit` sentinel is cast like ordinary data. | Cast only when the variable exists, then `else omit`. |
| `omit` appears inside rendered template text instead of dropping line | `omit` only has special meaning when building module arguments. | Use `{% if ... %}` blocks in templates to control whether lines are rendered. |
| Nested variable missing key `port` | Dictionary or intermediate level has no value. | Use `default`, check `is mapping`, or add safe fallback access. |
| Results differ between staging and production | Variable defined in multiple sources with different precedence. | Inspect inventory, group/host vars, role defaults, `-e`, and effective values. |

When diagnosing, walk through: **is the variable defined? → is its value null/falsey? → does the module require the parameter? → should the value be replaced or omitted?** This prevents slapping a broad `default` into a playbook and overwriting valid data.

## 8. Self-Check Questions

1. Why is an undeclared `missing_value` different from `missing_value: null`?
2. What happens to `replicas: 0` under `replicas | default(3)` vs. `replicas | default(3, true)`?
3. When `enabled: false` is passed as a module flag, why must you be careful with `default(omit, true)`?
4. Does `mandatory` reject `deployment_region: ""`? If not, what else is needed?
5. How do `owner: "{{ owner_name | default('root') }}"` and `owner: "{{ owner_name | default(omit) }}"` differ when `owner_name` is undefined?
6. If `owner_name: null`, does `default(omit)` omit the `owner` parameter?
7. Why should you not write `raw_uid | default(omit) | int`?
8. To suppress a config line in a `.j2` file, should you use `omit` or a Jinja2 `if` block?
9. When are role defaults more convenient than repeating `default` across many tasks?

**Hints:** (1) Undefined has no defined value, while null is a defined value; (2) keeps `0` vs. replaces with `3`; (3) `false` can be a valid setting; (4) no, add a non-empty string check via `assert`; (5) passes `root` vs. does not pass `owner`; (6) no; (7) you cannot type-cast the `omit` marker; (8) use `{% if ... %}`; (9) when a default applies across a role and needs to be overridden cleanly.

## References

- [Ansible — Using filters to manipulate data: handling undefined variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — `ansible.builtin.default` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/default_filter.html)
- [Ansible — `ansible.builtin.mandatory` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/mandatory_filter.html)
- [Ansible — The `undef()` function](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating_undef.html)
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
