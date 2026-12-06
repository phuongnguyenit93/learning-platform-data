# Managing Native Data Types and Avoiding Nested Jinja Interpolation in Expressions

## 1. Goal: Properly Typed Data, Single-Layer Jinja2 Expressions

Ansible combines inventory, YAML variables, playbooks, roles, collections, and Jinja2 to generate configurations for each target host. In that workflow, a value may start as an **integer**, **boolean**, **list**, or **dictionary**, then pass through a Jinja2 expression before reaching a module. If types are written carelessly, tasks behave unexpectedly: the string `"false"` is evaluated differently from boolean `false`, a list turns into a display string, or an integer filter receives invalid input.

Another common mistake is **nested Jinja interpolation inside expressions**: placing `{{ ... }}` inside another `{{ ... }}` expression, or putting interpolation braces inside `when` conditionals that are already expressions. This causes syntax errors, warnings, unpredictable output, or misleads readers into thinking Ansible performs two rendering passes.

After this lesson, learners will be able to:

- Recognize native types in YAML and distinguish them from rendered text strings.
- Choose the right syntax for **module parameters**, **`when` conditionals**, **`loop` items**, and **`.j2` template files**.
- Access dictionaries, lists, and `hostvars` in a single Jinja2 expression without nesting `{{ }}`.
- Use `type_debug`, `assert`, and casting filters to validate inputs before execution.
- Spot risks when variables from inventory, roles, Vault, and external feeds arrive with unexpected types.

**Guiding rule:** declare data using native YAML types, write each Jinja2 calculation in **a single expression**, and convert to strings only when text is genuinely needed.

## 2. Three Distinct Stages: YAML → Jinja2 → Module

```mermaid
flowchart LR
    A["Data sources: inventory, vars, role defaults, facts"]
    B["YAML parse: bool, int, list, dict, string"]
    C["Ansible/Jinja2: evaluate per host and task"]
    D["Module receives parameters and checks types"]
    E["Target host state / task result"]
    F["template .j2: emit text for config file"]
    A --> B --> C
    C --> D --> E
    C --> F
```

These steps are connected, yet distinct:

1. **YAML parser** reads `true` as boolean, `8080` as integer, `[80, 443]` as list, and `{host: web01}` as mapping.
2. **Ansible/Jinja2** resolves variables and evaluates expressions in host/task context—e.g., picking `ports[environment]` or filtering `app_port | int`. Type preservation after rendering depends on `ansible-core` version, expression context, and plugin/module.
3. **Module** accepts parameters per its own specification and may validate/coerce types; meanwhile `ansible.builtin.template` produces a **text file**, so file content is ultimately character text.

You cannot infer the final type **solely from quotes** in YAML containing Jinja2. For instance, `port: "{{ requested_port | int }}"` must be quoted so YAML parses `{{` cleanly, yet quotes alone do not tell you whether the module sees a string or integer across all versions/contexts. Whenever type matters, inspect with `type_debug` and check the module's parameter spec.

### 2.1. YAML Data Type Reference

```yaml
---
app_enabled: true             # boolean
maintenance_enabled: false    # boolean
app_port: 8080                # integer
ratio: 0.75                   # float
app_name: "catalog"           # string
port_as_text: "8080"          # string, distinct from integer 8080
disabled_as_text: "false"     # string, distinct from boolean false
allowed_ports: [8080, 8081]  # list of integers
endpoints:                   # dictionary/map
  staging:
    host: "web.internal"
    port: 8080
  production:
    host: "web.example"
    port: 8443
optional_value: null         # null/None
```

| Need | Declare As | Avoid Confusing With |
| --- | --- | --- |
| Enable/disable a feature | `app_enabled: false` | `app_enabled: "false"` (string) |
| Network port | `app_port: 8080` | `app_port: "8080"` (string) |
| Multiple ports | `allowed_ports: [8080, 8081]` | `"8080,8081"` (single string) |
| Per-environment config | `endpoints: {staging: {port: 8080}}` | String containing dict-like text |
| No value | `optional_value: null` | String `"null"` |

In particular, **YAML inventories and YAML var files** preserve types clearly. In **INI** inventories, value parsing on host lines can differ from `[group:vars]` sections; avoid assuming a text token like `false` always converts to a YAML-style boolean. For structured config variables, prefer `group_vars/*.yml` or `host_vars/*.yml`.

### 2.2. The Truth About the String `"false"`

In standard Jinja2 logic, any non-empty string is **truthy** even when its characters spell `"false"`. Ansible has version-specific conditional evaluation and coercion behaviors, yet you should never depend on implicit conversions. When you mean boolean, pass a real boolean:

```yaml
vars:
  feature_enabled: false

tasks:
  - name: Run only if feature is enabled
    ansible.builtin.debug:
      msg: "Feature is enabled"
    when: feature_enabled
```

If input must arrive as a string, validate against allowed values before applying `| bool`. Blind casting does not replace input validation, because unexpected strings can raise warnings, errors, or unwanted conversions.

## 3. Where `{{ ... }}` Belongs—and Where It Does Not

The `{{` and `}}` delimiters **output an evaluated expression** inside a Jinja2 template. Inside an expression, use variable names, operators, and filters directly. Several playbook fields, especially conditionals, **are already evaluated by Ansible as Jinja2 expressions**, so `{{ }}` must not be added.

### 3.1. Module Values: Use One Interpolation Pair per Expression

```yaml
---
- name: Display selected endpoint
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    environment: staging
    endpoints:
      staging:
        host: "127.0.0.1"
        port: 8080
  tasks:
    - name: Print target address
      ansible.builtin.debug:
        msg: "http://{{ endpoints[environment]['host'] }}:{{ endpoints[environment]['port'] }}/health"
```

Here **two independent expressions** sit inside one text string; neither expression embeds a nested `{{ }}`. `msg` evaluates to a URL string because the destination parameter is a display message.

When a YAML value starts with `{{`, wrap it in quotes so YAML does not parse braces as a flow mapping:

```yaml
# Correct: YAML wraps the expression in quotes
message: "{{ app_name }}"

# Wrong: YAML parser may fail before Jinja2 even runs
# message: {{ app_name }}
```

### 3.2. `when`, `failed_when`, and `changed_when`: Write Bare Expressions

```yaml
---
- name: Demonstrate conditionals
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_enabled: true
    app_port: 8080
  tasks:
    - name: Run only when app is enabled and port is valid
      ansible.builtin.debug:
        msg: "Condition satisfied"
      when:
        - app_enabled
        - app_port > 1024
```

In `when`, `app_enabled` and `app_port > 1024` **are already expressions**. Writing `when: "{{ app_enabled }}"` or `when: "{{ app_port }} > 1024"` is an anti-pattern that triggers Jinja delimiter warnings, wrong evaluations, or errors across Ansible versions.

Likewise, in a validation command task:

```yaml
- name: Test Nginx configuration
  ansible.builtin.command: nginx -t
  register: nginx_validation
  changed_when: false
  failed_when: nginx_validation.rc != 0
```

`changed_when: false` and `failed_when: nginx_validation.rc != 0` are conditionals—**do not** wrap them in `{{ ... }}`. This snippet illustrates a host with Nginx installed; do not run it if the test environment lacks the service.

### 3.3. `assert.that`: A List of Direct Conditionals

```yaml
- name: Validate inputs
  ansible.builtin.assert:
    that:
      - app_enabled is boolean
      - app_port is integer
      - app_port >= 1
      - app_port <= 65535
    fail_msg: "app_enabled/app_port has an invalid type or range"
```

Items in `that` are evaluated as conditional expressions without `{{ }}`. If an input might not exist, check `is defined` before reading nested fields. `assert` catches bad values earlier than letting a module coerce invalid inputs.

### 3.4. `loop`: Expects a Real List

```yaml
vars:
  packages:
    - curl
    - git

tasks:
  - name: Display each package
    ansible.builtin.debug:
      msg: "Package {{ item }}"
    loop: "{{ packages }}"
```

`loop` expects a list/iterable. `loop: "{{ packages }}"` is the standard way to supply a list variable to the task keyword; inside `{{ }}` there is only `packages`, with no nested interpolation. If the variable holds `"curl,git"`, that is not a two-element list; fix the input data rather than hoping Ansible splits comma-separated strings automatically.

## 4. Nested Jinja Interpolation Anti-Patterns and Fixes

### 4.1. Accessing a Dictionary by Dynamic Key

Suppose:

```yaml
vars:
  environment: staging
  ports:
    staging: 8080
    production: 8443
```

**Wrong idea: interpolate once to build the key, then interpolate again.**

```jinja2
{{ ports['{{ environment }}'] }}
```

Here quotes make `'{{ environment }}'` a **literal key string**; it does not evaluate as an inner template. Dictionary `ports` has no key with those literal braces, so the lookup fails.

**Correct:**

```jinja2
{{ ports[environment] }}
```

`environment` is already a variable inside Jinja2 scope—no extra interpolation is needed for mapping lookup. With the sample data, this returns `8080`.

### 4.2. Accessing Another Host via `hostvars`

Suppose a play needs the IP of `web02`:

```yaml
vars:
  target_host: web02
```

**Wrong:**

```jinja2
{{ hostvars['{{ target_host }}']['ansible_host'] }}
```

**Correct:**

```jinja2
{{ hostvars[target_host]['ansible_host'] }}
```

If the host might omit `ansible_host`, apply an appropriate fallback:

```jinja2
{{ hostvars[target_host]['ansible_host'] | default(target_host) }}
```

This assumes `target_host` actually exists in inventory. Adding `default` on `ansible_host` does not turn a hostname missing from `hostvars` into a valid host.

### 4.3. Constructing Dynamic Variable Names via Nested Strings

Hard-to-maintain pattern:

```jinja2
{{ '{{ app_' ~ environment ~ '_port }}' }}
```

This produces a **string that looks like a template**, rather than reading the target variable directly. Do not rely on double-rendering to turn that string into a value.

A cleaner, type-safe design uses a mapping:

```yaml
vars:
  environment: staging
  app_ports:
    staging: 8080
    production: 8443
```

Then:

```jinja2
{{ app_ports[environment] }}
```

If an external API truly forces dynamic variable-name lookups, `lookup('ansible.builtin.vars', variable_name)` can be used with validated names. Even so, an explicit mapping is usually better because valid keys are easy to verify and name collisions are avoided.

### 4.4. Delimiters Inside Conditionals

| Error-Prone Syntax | Correct Syntax | Why |
| --- | --- | --- |
| `when: "{{ app_enabled }}"` | `when: app_enabled` | `when` is already an expression. |
| `when: "{{ app_port \| int }} > 1024"` | `when: (app_port \| int) > 1024` | Compare within one expression; do not render text and re-parse. |
| `failed_when: "{{ result.rc }} != 0"` | `failed_when: result.rc != 0` | Conditional accesses `register` data directly. |
| `msg: "{{ ports['{{ environment }}'] }}"` | `msg: "{{ ports[environment] }}"` | Key variable evaluates directly inside the existing expression. |
| `loop: "{{ '{{ packages }}' }}"` | `loop: "{{ packages }}"` | `loop` needs a list value, not a string containing Jinja syntax. |

In the table, `\|` is escaped so Markdown does not split table columns. Real expressions use `|`, e.g., `when: (app_port | int) > 1024`.

## 5. Preserving Native Types When Handling Dynamic Data

### 5.1. Typed Values vs. Display Strings

Suppose:

```yaml
vars:
  app_port: 8080
  allowed_ports: [8080, 8081]
```

These three uses serve different purposes:

```yaml
tasks:
  - name: Check port number in list
    ansible.builtin.assert:
      that:
        - app_port in allowed_ports

  - name: Print display message as text string
    ansible.builtin.debug:
      msg: "Current port: {{ app_port }}"

  - name: Inspect actual value types
    ansible.builtin.debug:
      msg: "app_port={{ app_port | type_debug }}, allowed_ports={{ allowed_ports | type_debug }}"
```

`app_port in allowed_ports` tests **an integer against a list of integers**, whereas `"Current port: {{ app_port }}"` is a display string. `type_debug` helps catch whether a value returned by inventory or plugins is `int`, `str`, `list`, or another type.

For variables built purely from single expressions, Ansible supports preserving native types depending on version and code path. Note that files written by `ansible.builtin.template` are always **text**; do not confuse file output with dictionary/list objects in tasks.

### 5.2. Intentional Type Casting and Input Validation

Common filters:

| Filter | Purpose | Notes |
| --- | --- | --- |
| `\| int` | Casts value to integer | Bad input may silently fall back to a default (e.g., 0), hiding errors; validate first |
| `\| float` | Casts to floating-point number | Does not replace range validation |
| `\| bool` | Normalizes supported boolean values | Do not apply arbitrarily to user strings; know accepted inputs |
| `\| string` | Converts value to string | Useful when module/file expects text; drops native type distinction |
| `\| default(...)` | Supplies value if variable is undefined | Second parameter `true` also treats falsey values as missing |
| `\| type_debug` | Inspects data type | Diagnostic tool; not a substitute for input validation |
| `\| to_json` / `\| to_nice_yaml` | Serializes mapping/list to text | Needed only when output is JSON/YAML text |
| `\| from_json` / `\| from_yaml` | Parses formatted text into structured data | Use only on trusted/validated input; errors on invalid syntax |

For example, these two expressions **behave differently**:

```jinja2
{{ feature_enabled | default(true) }}
{{ feature_enabled | default(true, true) }}
```

The first applies the default only when the variable is undefined. The second also replaces falsey values (`false`, `0`, empty string, empty list). If `false` means "feature disabled", passing `true` as the second argument can **silently re-enable the feature**.

For a port arriving from a string input source, validate format and range before casting:

```yaml
- name: Confirm port entered as digit string
  ansible.builtin.assert:
    that:
      - raw_port is defined
      - (raw_port | string) is match('^[0-9]+$')
      - (raw_port | int) >= 1
      - (raw_port | int) <= 65535

- name: Use integer port after validation
  ansible.builtin.debug:
    msg: "Valid port: {{ raw_port | int }}"
```

If input is already an integer, validate directly with `raw_port is integer`. When a module expects a numeric argument, check the module documentation for parameter type handling; `debug.msg` itself always prints text.

### 5.3. Pass Dictionaries and Lists as Structured Values

Given a package list:

```yaml
vars:
  packages:
    - curl
    - git
```

`ansible.builtin.apt` accepts a list of package names via `name`:

```yaml
- name: Install package list on Debian/Ubuntu
  ansible.builtin.apt:
    name: "{{ packages }}"
    state: present
```

This is a **single list-returning expression** passed to a list-capable module parameter. Do not manually join into `"curl,git"` expecting every module to split it; parameter types vary by module. If the target is a JSON config file, serialize once—e.g. `{{ app_config | to_nice_json }}` or `{{ app_config | to_nice_yaml }}` inside a template—rather than turning structures into strings prematurely.

## 6. Self-Contained Lab: Observing Types and Avoiding Nested Jinja

The following lab uses only `localhost` and `assert`, `set_fact`, and `debug`; no remote connections are needed. Its goal is to show **dynamic-key dictionary access**, native booleans, type validation, and display strings.

**File `native-types.yml`**:

```yaml
---
- name: Practice native types and single-layer Jinja2
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    environment: staging
    feature_enabled: false
    allowed_ports:
      - 8080
      - 8443
    endpoints:
      staging:
        host: 127.0.0.1
        port: 8080
      production:
        host: api.example.test
        port: 8443

  tasks:
    - name: Verify YAML data types before use
      ansible.builtin.assert:
        that:
          - environment in endpoints
          - feature_enabled is boolean
          - allowed_ports is sequence
          - allowed_ports is not string
          - endpoints[environment] is mapping
          - endpoints[environment]['port'] is integer
          - endpoints[environment]['port'] in allowed_ports
        fail_msg: "Invalid type or configuration for selected environment"

    - name: Select environment mapping in a single expression
      ansible.builtin.set_fact:
        selected_endpoint: "{{ endpoints[environment] }}"

    - name: Confirm result still has mapping structure
      ansible.builtin.assert:
        that:
          - selected_endpoint is mapping
          - selected_endpoint['port'] is integer

    - name: Display types and values
      ansible.builtin.debug:
        msg:
          - "feature_enabled: {{ feature_enabled | type_debug }}"
          - "allowed_ports: {{ allowed_ports | type_debug }}"
          - "selected_endpoint: {{ selected_endpoint | type_debug }}"
          - >-
            URL=http://{{ selected_endpoint['host'] }}:{{ selected_endpoint['port'] }}/health

    - name: Run only when feature is enabled
      ansible.builtin.debug:
        msg: "Feature is enabled"
      when: feature_enabled

    - name: Notify when port is allowed
      ansible.builtin.debug:
        msg: "Port {{ selected_endpoint['port'] }} is in the allowed list"
      when: selected_endpoint['port'] in allowed_ports
```

**Commands to run** (with a compatible Ansible installation):

```bash
ansible-playbook -i 'localhost,' native-types.yml --syntax-check
ansible-playbook -i 'localhost,' native-types.yml
```

Expected behavior: input validation passes; `selected_endpoint` is the `staging` mapping (`host=127.0.0.1`, `port=8080`); the `feature_enabled` task is skipped because of boolean `false`; the final task runs because `8080` is in `allowed_ports`. `type_debug` lets you confirm actual runtime types on your Ansible version.

**Change one variable at a time** to observe the effect:

| Change in `vars` | Expected Outcome | Lesson |
| --- | --- | --- |
| `feature_enabled: true` | Feature task runs | Booleans are native data, not the text `"true"` |
| `feature_enabled: "false"` | Boolean `assert` fails | String `"false"` is not a boolean |
| `environment: production` | Selects production mapping/port `8443` | Dynamic keys do not need nested `{{ }}` |
| `environment: unknown` | Input `assert` fails | Validate key membership before mapping lookup |
| `allowed_ports: "8080,8443"` | Sequence `assert` fails | A comma-separated string is not a list |
| `port: "8080"` in staging | Integer `assert` fails | Avoid turning numbers into strings |

This example models type and expression verification. In real systems, variables also come from `group_vars`, `host_vars`, role defaults, `--extra-vars`, facts, and Vault-decrypted secrets, so inspect **effective values and types after all sources merge**.

## 7. In `.j2` Files, Emit Text Deliberately

Suppose you need a simple config file for an application. `templates/app.conf.j2` might look like:

```jinja2
# Generated by Ansible
listen_port={{ selected_endpoint['port'] }}
endpoint_host={{ selected_endpoint['host'] }}
{% if feature_enabled %}
feature_mode=enabled
{% else %}
feature_mode=disabled
{% endif %}
allowed_ports={{ allowed_ports | join(',') }}
```

Here:

- `{{ ... }}` inserts **values** into the text file.
- `{% if ... %}` is a **Jinja2 control block**; its condition does not use `{{ }}`.
- `| join(',')` intentionally converts the list into comma-separated text because the sample config format requires it.
- The rendered file is text; `selected_endpoint['port']` being an integer in Ansible does not make the characters `8080` inside the text file an integer object.

Task invoking the module:

```yaml
- name: Generate configuration file from Jinja2
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: root
    mode: "0644"
```

This example targets a host with the relevant application and write permissions for the destination directory. Consider `become: true` when writing under `/etc`. Templates can render uniquely per host from `group_vars`/`host_vars` and roles, while `template` always produces a text file.

### 7.1. When You Need to Output Literal Jinja2 Characters

Sometimes the target file is itself a template for **another system**, such as Helm. To preserve `{{ ... }}` syntax for downstream processing, use a `raw` block:

```jinja2
{% raw %}
imageTag: "{{ .Values.image.tag }}"
{% endraw %}
```

`{% raw %}` tells Jinja2 to pass the enclosed text through untouched instead of parsing another template engine's syntax. This emits **literal characters**, which is completely different from nesting `{{ }}` to evaluate Ansible variables.

### 7.2. Security and Template Stability

Do not feed user-supplied input into a newly built Jinja string and **render it a second time** to resolve dynamic variables; that is hard to control and can expose variables users should not read. Pass external configuration inputs strictly as data, validate against allowlists/types, and serialize/escape for the target format. When tasks write files containing passwords, keys, or tokens, use Ansible Vault/secret managers and suppress exposure in output/`--diff` with `no_log: true` or `diff: false` as needed.

## 8. Verification and Troubleshooting

### 8.1. Verification Tools

```bash
# Check playbook and YAML syntax at the Ansible level
ansible-playbook -i 'localhost,' native-types.yml --syntax-check

# Run the example locally to verify actual runtime values
ansible-playbook -i 'localhost,' native-types.yml

# Real playbook: preview targeted hosts before making changes
ansible-playbook -i inventory.ini site.yml --list-hosts

# Simulate changes if modules support check mode; control diff output
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--syntax-check` catches many syntax and structural bugs, yet **cannot prove** Jinja expressions will have every variable defined or properly typed on a specific host. This example uses `assert` and `type_debug` because those checks execute in runtime context. In production operations, never print sensitive variables with `debug` or run `--diff` without controls.

### 8.2. Common Errors Table

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| YAML error near `{{` | Expression starts where YAML requires a quoted string | Write `value: "{{ variable }}"` |
| Warning about Jinja delimiters in `when` | Placed `{{ }}` where an expression is already expected | Write `when: variable` or `when: variable == expected` |
| `Undefined variable` when using `ports['{{ env }}']` | Looking up a literal key containing Jinja braces | Write `ports[env]`; verify `env in ports` |
| `expected list, got string` | A list was declared as a string | Use a YAML list and verify with `type_debug` |
| Feature accidentally enabled | String `"false"` or `default(..., true)` overrode false | Use real booleans; review fallback settings |
| Task uses wrong port | `"8080"` vs. `8080`, or higher-precedence variable override | Inspect `type_debug` and final variable source |
| `\| int` yields unexpected `0` | Invalid input coerced using default value | `assert` type, pattern, and range beforehand |
| `hostvars[target_host]` lacks data | Host missing from inventory or facts not gathered | Verify host presence, `--limit`, and data availability timing |
| Rendered template has stray characters or missing lines | Jinja2 whitespace control, `if`/`for` structure, or wrong serialization | Render in test environment, inspect diff, validate output file |
| Value is list/dict in task yet text in file | `template` outputs text; serialized for config format | Intentional conversion; verify against target file schema |

## 9. Self-Check Exercises

**Question 1.** Distinguish the types of `feature_enabled: false` and `feature_enabled: "false"`. Why is using `"false"` in conditionals risky?

**Question 2.** With `environment: staging` and `ports: {staging: 8080}`, which expression is valid: `{{ ports['{{ environment }}'] }}` or `{{ ports[environment] }}`? Explain.

**Question 3.** Rewrite the following conditional without nested Jinja: `when: "{{ app_port | int }} > 1024"`.

**Question 4.** When `loop` expects packages `curl` and `git`, why is `packages: [curl, git]` better than `packages: "curl,git"`?

**Question 5.** A task needs default `true` if a variable is undefined, yet must keep an explicit `false` unchanged. Should you use `default(true)` or `default(true, true)`?

**Question 6.** When is `{{ selected_endpoint['port'] }}` treated as text? When must you verify the numeric type of `selected_endpoint['port']`?

**Question 7.** You are generating a Helm file that must preserve `{{ .Values.image.tag }}`. How do you stop Ansible's Jinja2 from trying to evaluate it?

**Reference Answers:** (1) `false` is a boolean, `"false"` is a string and can cause wrong conditional evaluation or unexpected casts. (2) `{{ ports[environment] }}` uses the variable directly as the dictionary key. (3) `when: (app_port | int) > 1024`. (4) `loop` expects a list of elements, not a comma-separated string. (5) `default(true)` because it replaces only undefined variables. (6) In `debug.msg` or a template file, port digits are text; before arithmetic/comparisons or passing to modules requiring integers, validate the numeric type. (7) Wrap with `{% raw %}...{% endraw %}` to preserve downstream syntax literally.

## References

- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — ansible.builtin.type_debug filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
