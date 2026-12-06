# Managing Default Values, Required Variables, and Undefined Data in Ansible

## 1. Why Must We Distinguish These Three Value Categories?

In Ansible, the same playbook or role can run across dozens of machines using inventory, SSH connections, modules, and Jinja2 templates. Variables enable reusing one configuration across many hosts, groups, and environments. However, using variables raises three questions that must be answered clearly before deployment:

1. **Is there a sensible default value?** For example, the application listens on port `8080` if no other setting is given.
2. **Must the variable be explicitly declared?** For example, a production domain name or database identifier cannot be guessed automatically.
3. **If a variable does not exist, what should the system do?** It might choose a fallback value, omit an optional parameter, skip a task, or halt with a clear error message.

This material belongs to the **Variables** section of the Ansible module. Handling variables properly keeps configuration consistent across inventories, roles, collections, and `dev`/`staging`/`production` environments. For sensitive variables, operators must also combine mechanisms such as Ansible Vault or a secret manager rather than creating insecure default secrets.

Consider an example:

~~~yaml
app_port: 8080
app_debug: false
app_domain: app.example.internal
~~~

`app_port` can have a shared default; `app_debug` must retain `false` when explicitly specified; and `app_domain` in production normally requires an exact declaration. Confusing these three cases can let a playbook succeed while producing a misconfiguration that operators struggle to spot.

## 2. Core Concepts: Undefined, Null, Empty, and False

Jinja2 and Ansible distinguish an **undefined variable** from a variable that is defined yet holds a specific value. Distinguish at least the following:

| State | YAML / Expression Example | Meaning |
|---|---|---|
| Undefined | No declaration of `app_port` in the active context | Cannot read a valid value without handling it |
| Defined as `null`/`None` | `app_port: null` | Variable name exists, with a null value |
| Empty string | `app_domain: ""` | Value exists, with string length 0 |
| Boolean false | `app_debug: false` | Flag explicitly set to false |
| Number 0 | `retry_count: 0` | A valid integer; sometimes means "do not retry" |
| Empty list | `allowed_ips: []` | List exists, with zero elements |
| Empty dictionary | `labels: {}` | Mapping exists, with zero keys |

**Undefined is not synonymous with false, null, or empty.** This is the root cause of many bugs when using the `default` filter.

Example:

~~~yaml
vars:
  enabled: false
  retries: 0
  aliases: []
  description: ""
  optional_value: null
  # unknown_value is not declared at all
~~~

`enabled`, `retries`, `aliases`, `description`, and `optional_value` are all **defined**. Only `unknown_value` is undefined in this example. Explicit values can carry important business meaning and should not be silently replaced.

YAML data type note: `enabled: false` is a boolean; `enabled: "false"` is a string. In conditionals, verify both the **type** and **intent** of data rather than assuming the string `"false"` behaves like boolean `false`. In practice exercises, declare numbers, booleans, lists, and mappings using their native types.

## 3. The Jinja2 `default` Filter: Supplying Fallback Values

### 3.1. Supplying a Default When a Variable Is Undefined

Syntax:

~~~jinja2
{{ variable_name | default(fallback_value) }}
~~~

Task example:

~~~yaml
- name: Display application port
  ansible.builtin.debug:
    msg: "Application port: {{ app_port | default(8080) }}"
~~~

If `app_port` is undefined, `default(8080)` returns `8080`. If `app_port: 9090`, the result is `9090`.

In a multi-environment playbook:

~~~yaml
---
- name: Illustrate application defaults
  hosts: web
  gather_facts: false
  tasks:
    - name: Display options
      ansible.builtin.debug:
        msg:
          - "Port: {{ app_port | default(8080) }}"
          - "App name: {{ app_name | default('catalog') }}"
          - "Retry count: {{ retry_count | default(3) }}"
~~~

This technique works well for parameters that are **optional and have a valid fallback**. Do not supply a dummy domain or fake credentials as defaults when omitting them ought to halt deployment.

### 3.2. Second Parameter: Replacing "Falsy" Values Too

`default(value)` normally replaces only **undefined** variables. You can enable the second parameter to replace "falsy" values as well:

~~~jinja2
{{ app_domain | default('app.example.internal', true) }}
~~~

Here, if `app_domain` is an empty string, it falls back to the backup domain. However, this also replaces `false`, `0`, or an empty list when they appear in that context.

| Value of `retry_count` | `retry_count \| default(3)` | `retry_count \| default(3, true)` |
|---|---|---|
| Undefined | `3` | `3` |
| `0` | `0` | `3` |
| `2` | `2` | `2` |
| `null` | `null` | `3` |

If `retry_count: 0` means "do not retry," using `default(3, true)` **alters the operator's intent**. Likewise, when `feature_enabled: false` is deliberate, `default(true, true)` can enable a feature unintentionally.

**Rule:** prefer `default(value)` for *undefined* cases. Use `default(value, true)` only when requirements explicitly state that empty/falsy values must also be treated as missing.

### 3.3. When Null Must Be Handled Differently from Undefined

Suppose:

~~~yaml
vars:
  app_port: null
~~~

The expression `app_port | default(8080)` does not automatically turn `null` into `8080` under default behavior. If null is forbidden, the right response is usually to **fail explicitly** rather than silently substituting another value:

~~~yaml
- name: Validate app_port when declared
  ansible.builtin.assert:
    that:
      - app_port is defined
      - app_port is not none
    fail_msg: "app_port must be declared with a non-null value"
~~~

For genuinely optional variables, you can omit the parameter via `default(omit)` as shown in Section 6. However, if an operator intentionally sets `null`, decide explicitly whether null means "unconfigured" or invalid input.

## 4. Putting Defaults in the Right Place: Role Defaults, Vars, and Inventory

### 4.1. Role Defaults

When building reusable roles, place **overridable values** in `roles/<role_name>/defaults/main.yml`:

~~~text
roles/
  web_app/
    defaults/
      main.yml
    tasks/
      main.yml
    templates/
      app.conf.j2
~~~

Example `roles/web_app/defaults/main.yml`:

~~~yaml
---
web_app_port: 8080
web_app_user: www-data
web_app_debug: false
web_app_log_level: info
~~~

Role defaults have low precedence in Ansible's variable precedence system, making them ideal for inventory or deployment-level variables to override per environment. For staging:

~~~yaml
# group_vars/staging.yml
web_app_port: 8081
web_app_log_level: debug
~~~

And production:

~~~yaml
# group_vars/production.yml
web_app_port: 80
web_app_debug: false
~~~

This example assumes the inventory actually defines `staging` and `production` groups and that you verify variables load from the expected sources. Defining role defaults lets role consumers see supported options without guessing. Prefixing variable names with `web_app_` also reduces name collisions with other roles.

### 4.2. Custom Variables and Precedence

When a variable name appears in multiple places, the final value depends on **variable precedence**. Common sources include:

| Source | Typical Purpose | Notes |
|---|---|---|
| `roles/web_app/defaults/main.yml` | Fallback values callers can customize | Generally at low precedence |
| `group_vars/...` | Shared settings for a host group | Overlapping groups must be managed carefully |
| `host_vars/...` | Values specific to one host | Usually overrides values from group vars |
| Play `vars:`, `vars_files`, role vars | Play/role-scoped variables | Have distinct precedence; consult docs for exact cases |
| `--extra-vars` / `-e` | Overrides at Ansible invocation time | Very high variable precedence |

This summarizes **common sources**, not the complete Ansible precedence table. For instance, `role vars` has different precedence from `role defaults` and is generally intended for values not meant to be overridden easily. Additionally, several cases depend on scope and evaluation timing.

Example run:

~~~bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal \
  -e 'web_app_port=9090'
~~~

The `9090` value from extra vars can override `8080` in role defaults and any same-named inventory value. Therefore, record any `-e` flags used in operations, especially against production.

**Do not use `-e 'password=...'` to pass secrets if doing so exposes them in shell history, logs, or process lists.** Use a governed secret delivery mechanism combined with Vault or a secret manager and limit output.

### 4.3. How Do Role Defaults Differ from `default` in Templates?

Suppose a role already declares `web_app_port: 8080` in `defaults/main.yml`. When reading `{{ web_app_port }}` in a template, Ansible already has a valid value. The `default(8080)` filter is no longer needed just to compensate for an undeclared variable.

The two mechanisms serve distinct roles:

- **Role defaults:** publish shared default options that are easy to locate and override.
- **`default` filter:** handles a specific value at the **point of use**, particularly when an input is genuinely optional.

If `| default(8080)` is sprinkled everywhere in templates, maintainers struggle to find the authoritative value and see which inputs the role requires. For required variables, demand the input and validate explicitly.

## 5. Required Variables: `mandatory` and `assert`

### 5.1. Using the `mandatory` Filter

When a variable **must be supplied** and has no sensible default:

~~~jinja2
{{ deployment_domain | mandatory }}
~~~

If `deployment_domain` is undefined, Ansible's `mandatory` filter raises an error instead of allowing a fallback. Example task using it:

~~~yaml
- name: Display selected domain
  ansible.builtin.debug:
    msg: "Domain: {{ deployment_domain | mandatory }}"
~~~

Remember: `mandatory` **catches undefined variables**; it does not replace checking empty strings, null, data types, or valid values. A variable can be "defined" yet still hold an invalid value.

For secret data, do not print values in `debug` like the domain example above. Validate existence and format without exposing content.

### 5.2. Using `ansible.builtin.assert` for Business Validation

Suppose a production application requires:

- `deployment_domain` must be a non-empty string.
- `web_app_port` must be an integer within the valid port range.

Example playbook:

~~~yaml
---
- name: Validate inputs before configuring
  hosts: web
  gather_facts: false
  tasks:
    - name: Ensure critical variables are declared
      ansible.builtin.assert:
        that:
          - deployment_domain is defined
          - web_app_port is defined
        fail_msg: "deployment_domain and web_app_port must be declared"

    - name: Verify domain is non-empty
      ansible.builtin.assert:
        that:
          - deployment_domain is string
          - deployment_domain | length > 0
        fail_msg: "deployment_domain must be a non-empty string"

    - name: Verify port is a valid integer
      ansible.builtin.assert:
        that:
          - web_app_port is integer
          - web_app_port >= 1
          - web_app_port <= 65535
        fail_msg: "web_app_port must be an integer from 1 to 65535"
~~~

This example uses **properly typed YAML variables**, such as `web_app_port: 8080`. If inputs arrive from CLI `-e 'web_app_port=8080'` or external systems, the variable may be supplied as a string; in that case, define explicit casting rules and error handling. In Ansible, `-e '{"web_app_port": 8080}'` helps preserve numeric types in JSON extra vars.

Validating inputs early makes the playbook fail with clear messages before running tasks that alter packages, files, or services. Operationally, this is part of pre-change validation before broad rollout.

### 5.3. Validating Secret Variables Without Exposing Values

Suppose an application requires `app_api_token` from Vault or a secret manager:

~~~yaml
- name: Ensure token has been provided
  ansible.builtin.assert:
    that:
      - app_api_token is defined
      - app_api_token is string
      - app_api_token | length > 0
    fail_msg: "Missing or invalid app_api_token"
    quiet: true
  no_log: true
~~~

This example assumes the token is a string. `no_log: true` helps limit exposure in task output; it does not replace access controls, variable source protection, or log handling outside Ansible. Never create a placeholder token like `changeme` for real environments, and never use `default('placeholder')` to mask missing secret configuration.

## 6. `default(omit)`: Omitting Optional Parameters

Some modules have **optional parameters**. When the corresponding variable is undeclared, you can let the module apply its own default behavior by omitting the parameter completely:

~~~yaml
- name: Create application account
  ansible.builtin.user:
    name: "{{ app_user | mandatory }}"
    state: present
    shell: "{{ app_shell | default(omit) }}"
  become: true
~~~

If `app_shell` is undefined, `default(omit)` instructs Ansible **not to pass the `shell` argument to the module**. The module or OS then applies its default behavior for an omitted parameter. If `app_shell` has a value, the module receives that value.

Comparison:

| Expression | When `app_shell` Is Undefined |
|---|---|
| `app_shell \| default('/bin/bash')` | Passes `/bin/bash` to the `shell` parameter |
| `app_shell \| default(omit)` | **Does not pass** the `shell` parameter |
| `app_shell \| mandatory` | Fails with an error due to missing variable |

`omit` has special semantics on **module parameters**. Do not use it as a display string in configuration templates or treat it as a regular value to write to files.

Another pitfall is chaining additional filters after `omit`, such as `{{ app_shell | default(omit) | lower }}`. Subsequent filters can process the sentinel value unexpectedly. When multiple transformations are needed, split the condition or use expressions with an explicit fallback instead of applying arbitrary filters on top of `omit`.

## 7. Using `is defined`, `is undefined`, and `when`

In conditional tasks, you can verify a variable exists before using it:

~~~yaml
- name: Enable feature only if requested
  ansible.builtin.debug:
    msg: "Reporting feature enabled"
  when:
    - reporting_enabled is defined
    - reporting_enabled | bool
~~~

`when` takes conditional expressions and **does not need** wrapping in `{{ ... }}`. Here, Ansible runs the task only when `reporting_enabled` is defined and evaluates to true.

Two fundamental tests:

~~~jinja2
variable_name is defined
variable_name is undefined
~~~

Example configuring a webhook only when declared and non-empty:

~~~yaml
- name: Print webhook when configured
  ansible.builtin.debug:
    msg: "Webhook is configured"
  when: webhook_url is defined and (webhook_url | length > 0)
~~~

This string example should not print sensitive URLs directly in `debug`. Conditions may also require type checks when data comes from multiple sources.

### A Common Logic Mistake

Unintended logic:

~~~yaml
- name: Feature check task
  ansible.builtin.debug:
    msg: "Configured"
  when: feature_enabled is defined
~~~

This task still runs when `feature_enabled: false` because the variable **is defined**. If the goal is to run only when the feature is enabled, use:

~~~yaml
- name: Feature check task
  ansible.builtin.debug:
    msg: "Enabled"
  when: feature_enabled | default(false) | bool
~~~

Here, undeclared means disabled; if boolean `false` is declared, the result remains disabled. Avoid untyped strings so boolean coercion causes no surprises.

### Undefined in `register` Results and Skipped Tasks

After a task with `register`, the result may come from a task skipped by `when`. Do not infer "variable is defined" means "the task actually ran and succeeded":

~~~yaml
- name: Probe service when requested
  ansible.builtin.command: systemctl is-active nginx
  register: nginx_probe
  changed_when: false
  when: run_nginx_probe | default(false) | bool

- name: Display result when probe ran
  ansible.builtin.debug:
    msg: "Nginx: {{ nginx_probe.stdout }}"
  when:
    - nginx_probe is defined
    - nginx_probe is not skipped
    - nginx_probe is succeeded
~~~

When a task is skipped, `register` can hold a result object with `skipped: true` rather than `stdout` from command execution. Check both `is skipped`/`is succeeded` and whether fields actually exist in the result. This example assumes the host uses systemd and `systemctl`; hosts without systemd require a different service check.

## 8. Accessing Nested Data Without Breaking Templates

Inventories or vars can contain dictionaries:

~~~yaml
app_config:
  name: catalog
  http:
    port: 8080
    tls: false
~~~

The expression `app_config.http.port` reaches the port when all levels actually exist. If `app_config` or `http` is missing, deep access can raise an undefined error depending on version and template context. Do not rely on tacking a single `default` onto the end of the chain without understanding the input structure.

A safer pattern for **optional dictionaries** normalizes each level before accessing:

~~~yaml
- name: Select port from optional configuration
  ansible.builtin.debug:
    msg: >-
      HTTP port:
      {{
        ((app_config | default({})).get('http', {}) | default({}, true))
        .get('port', 8080)
      }}
~~~

The example above **assumes** `app_config` and `http` (if present) are mappings/dictionaries. If someone sets `app_config: "invalid"` or `http: 123`, calling `.get` will still fail. For critical inputs, prefer validating structure with `assert` rather than hiding malformed data under defaults.

For YAML with complex nested structures, you can declare centralized default mappings:

~~~yaml
app_config_defaults:
  http:
    port: 8080
    tls: false
~~~

Then use `combine(recursive=True)` to merge an override dictionary when requirements allow:

~~~yaml
- name: Combine default configuration and overrides
  ansible.builtin.set_fact:
    effective_config: >-
      {{
        app_config_defaults
        | combine(app_config_override | default({}), recursive=True)
      }}
~~~

`combine(recursive=True)` merges nested dictionaries. It is **not a schema validator** and does not automatically check whether the HTTP port is valid, TLS has the right type, or required fields exist. When merging lists, you must also understand list-merge policies for your version/module rather than assuming lists automatically append.

## 9. Practical Sequence: Defaults, Required Validation, Execution

Suppose a team deploys an application across multiple web servers. They require:

- `web_app_port` has a sensible default, overridable per environment.
- `web_app_debug` defaults to off and must remain `false` when explicitly set.
- `deployment_domain` is required.
- `app_shell` is optional; if omitted, do not set the account's shell.

You can structure the inputs as:

~~~yaml
# roles/web_app/defaults/main.yml
web_app_port: 8080
web_app_debug: false
~~~

~~~yaml
# group_vars/production.yml
web_app_port: 80
deployment_domain: shop.example.com
~~~

Sample playbook validating before use:

~~~yaml
---
- name: Validate variables before configuration
  hosts: web
  gather_facts: false
  roles:
    - web_app
  pre_tasks:
    - name: Require deployment domain to be configured
      ansible.builtin.assert:
        that:
          - deployment_domain is defined
          - deployment_domain is string
          - deployment_domain | length > 0
        fail_msg: "Missing valid deployment_domain"

    - name: Validate port range
      ansible.builtin.assert:
        that:
          - web_app_port is integer
          - web_app_port >= 1
          - web_app_port <= 65535
        fail_msg: "web_app_port must be an integer between 1 and 65535"
~~~

In this example, the playbook requires an actual `web_app` role and an inventory defining the `web` group; the role's implementation tasks are outside the example's scope. With this playbook structure, `pre_tasks` execute before role tasks (under standard execution settings), catching missing inputs before the role alters systems.

**Important note on where defaults live:** Because role defaults belong to the role, Ansible loads them according to role processing rules. Before adopting this pattern broadly, confirm role defaults are present in `pre_tasks` context for your Ansible version and role declaration style. To decouple completely from role load timing, place input checks at the start of the role's `tasks/main.yml` or keep defaults in a source loaded explicitly prior to validation.

Pre-run verification workflow:

~~~bash
# Check structure and syntax evaluable before execution
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Inspect targeted hosts
ansible-playbook -i inventory.ini deploy.yml \
  --limit 'web01.example.internal' --list-hosts

# Preview changes, noting check mode does not simulate all modules
ansible-playbook -i inventory.ini deploy.yml \
  --limit 'web01.example.internal' --check --diff
~~~

`--syntax-check` does not prove every variable will be defined at runtime. `--check` does not replace input validation; some tasks may be skipped or inaccurately evaluated in check mode. During real deployments, verify the inventory, input conditions, and post-run application state.

## 10. Troubleshooting Variable Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `'variable_name' is undefined` | Misspelled variable, `group_vars`/`host_vars` not loaded, missing `vars_files`, or wrong scope | Verify exact name, source, and active host; use `mandatory`/`assert` for required variables |
| Template outputs unexpected default value | `default(value, true)` replaced `false`, `0`, or an empty string | Use `default(value)` when handling only undefined |
| Conditional runs even though flag is false | Used `when: flag is defined` | Use `when: flag \| default(false) \| bool` when checking an enabled flag |
| `default(omit)` does not behave as expected | Applied another filter after sentinel `omit` or used it in text | Use `omit` only directly on module parameters and separate transformations |
| Nested dictionary variable fails | Path like `config.http.port` is missing a level or has the wrong type | Validate schema, use mapping defaults and `combine` where suitable |
| Wrong boolean/number type | Variable supplied as a string from YAML/CLI/API | Normalize types, validate with `assert`, and pass typed extra vars |
| Role uses unexpected value | Same variable overridden by a higher-precedence source | Check `host_vars`, `group_vars`, role vars, extra vars, and variable policy |
| Task after `register` reports missing `stdout` | Task was skipped or result schema differs | Check `is defined`, `is skipped`, `is succeeded`, and available fields |
| Secret appears in logs | Debugged sensitive variable, printed shell commands/args, or lacked output controls | Do not print secrets; use Vault/secret manager, `no_log`, and proper permissions |
| Check mode passes variable checks but real run fails | Task evaluated only on live run or skipped in check mode | Place required checks early with `assert`; test on a small scope and verify afterward |

In Ansible, `ansible-inventory -i inventory.ini --host web01.example.internal` helps inspect effective inventory variables for a host, though it does not show all variables created during playbook execution. Inventory output may contain sensitive info; view and share it only within authorized boundaries.

## 11. Checklist Before Using Variables in Production

- [ ] **Classify clearly:** optional with valid default, required, secret, or runtime-computed.
- [ ] **Declare defaults in one place:** use role defaults or an appropriate shared config source; prefix names to prevent collisions.
- [ ] **Preserve explicit values:** never use `default(..., true)` when `false`, `0`, or empty lists are valid values.
- [ ] **Fail fast:** use `mandatory` to catch undefined and `assert` to check types, ranges, and lengths.
- [ ] **Omit parameters properly:** use `default(omit)` for genuinely optional module parameters.
- [ ] **Check override sources:** know which group, host, role, and extra vars determine the final value.
- [ ] **Protect secrets:** avoid debugging/echoing secrets and choose proper storage, permissions, and encryption.
- [ ] **Target the right hosts:** run `--list-hosts`, evaluate `--check --diff` with awareness of its limits, and test on a small environment first.
- [ ] **Verify results:** inspect generated config and application behavior, not just `failed=0` in the recap.

## 12. Questions and Practice Exercises

### Exercise A — Determine the Result of `default`

Given:

~~~yaml
vars:
  retries: 0
  enabled: false
  tags: []
  label: ""
  optional_endpoint: null
  # timeout is not declared
~~~

Determine the output of:

1. `{{ retries | default(3) }}`
2. `{{ retries | default(3, true) }}`
3. `{{ enabled | default(true) }}`
4. `{{ label | default('unnamed', true) }}`
5. `{{ timeout | default(30) }}`
6. `{{ optional_endpoint | default('https://example.com') }}`

**Hints:** respectively `0`, `3`, `false`, `unnamed`, `30`, and `null`. Item 2 highlights that `0` gets replaced when the second argument is true; item 6 highlights that `null` is already defined.

### Exercise B — Choose the Right Handling Mechanism

For each requirement, choose `default`, `mandatory`, `assert`, `default(omit)`, or `when`:

1. Application has default port 8080, overridable per environment.
2. Production requires a non-empty domain string.
3. User creation: when shell is omitted, let the module use the OS default behavior.
4. Enable debug config only when `debug_enabled` is true; treat undeclared as false.
5. Allowed IP list may be empty; must never be replaced automatically with a permissive value.
6. Application token comes from Vault, must exist, and must never appear in logs.

**Hints:** (1) role defaults/`default(8080)`; (2) `assert` checking `is defined`, string type, and length; (3) `default(omit)`; (4) `when: debug_enabled | default(false) | bool`; (5) preserve empty list, avoid `default(..., true)`; (6) validate with `assert`, apply `no_log`, and manage secrets properly.

### Exercise C — Spot the Bug in the Playbook

The snippet below risks overriding explicit settings:

~~~yaml
- name: Print configuration values
  ansible.builtin.debug:
    msg:
      - "Debug: {{ web_app_debug | default(true, true) }}"
      - "Retries: {{ retry_count | default(5, true) }}"
~~~

If inventory sets `web_app_debug: false` and `retry_count: 0`, both values turn into `true` and `5` when formatting the message. Fix it to:

~~~yaml
- name: Print configuration values
  ansible.builtin.debug:
    msg:
      - "Debug: {{ web_app_debug | default(false) }}"
      - "Retries: {{ retry_count | default(5) }}"
~~~

In practice, prioritize validating types and validity at the start of a play/role if they affect system state. `debug` is for non-sensitive data; never use it to print tokens or passwords.

**Operational conclusion:** Defaults support configuration reuse; `mandatory` and `assert` fail early when critical inputs are missing; `is defined`/`when` and `default(omit)` handle optional data cleanly. The core principle is defining the business semantics of **undefined**, **null**, **false**, **0**, and **empty** before writing Jinja2 expressions, ensuring the playbook configures the right hosts into the exact intended state.
