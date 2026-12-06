# The Role of Jinja2 in Ansible Expressions and Configuration Templates

## Learning Objectives

After this lesson, you will be able to:

- Explain why Ansible needs **Jinja2** to turn the same playbook into configurations tailored to each host and environment.
- Distinguish between **Jinja2 expressions** used in variable values, module parameters, and conditionals, and **`.j2` template files** used to generate complete file contents.
- Read and use the three delimiter types `{{ ... }}`, `{% ... %}`, and `{# ... #}`; apply filters, tests, conditionals, and loops appropriately.
- Understand how template data is sourced from inventory, `group_vars`, `host_vars`, roles, and facts; understand that template rendering typically occurs on the **control node**.
- Build a hands-on example: a single template generating different JSON configurations for two hosts while preserving idempotent results across re-runs.
- Preview changes, detect variable/type errors, avoid exposing secrets, and distinguish syntactically valid output from semantically valid application configuration.

## 1. Why Does Jinja2 Exist in Ansible?

A DevOps team managing multiple servers often needs the same **configuration structure**, but different **configuration values**. For example:

| Attribute | Host `web01` | Host `web02` |
| --- | --- | --- |
| Environment | `dev` | `dev` |
| Logical name | `web01` | `web02` |
| Application port | `8080` | `8080` |
| Backend list | Read from `web` group variables | Read from the same `web` group variables |
| Node name shown in config | `web01` | `web02` |

If you create a separate configuration file for each server, content gets duplicated and easily drifts. If you hardcode these values in the playbook, switching environments from `dev` to `production` can require editing many tasks.

**Jinja2 is an expression and template rendering engine** that lets Ansible take data from variables and produce values or configuration files tailored to each host. The "how-to" logic lives in the playbook, role, or template; the "data" can live in the inventory, group/host variables, or other sources provided by Ansible.

Simple example:

```jinja2
Managed host: {{ inventory_hostname }}
```

On `web01`, the result would be:

```text
Managed host: web01
```

The same expression applied to `web02` becomes `Managed host: web02`. `inventory_hostname` is a special Ansible variable representing the **host name in the inventory**; it does not necessarily match DNS or the `ansible_host` address used for connecting.

### 1.1. The Role of Jinja2 in the Automation Flow

```mermaid
flowchart LR
    A["Inventory and group_vars/host_vars"] --> C["Variables of current host"]
    B["Playbook / role / .j2"] --> D["Jinja2 renderer on control node"]
    C --> D
    D --> E["Module parameter values or file content"]
    E --> F["Ansible module applies to managed node"]
    F --> G["Desired configuration state"]
```

Ansible typically renders Jinja2 on the **control node** before passing the required parameters or content to the managed node. With the `ansible.builtin.template` module, the `.j2` file is processed on the Ansible side, and then the rendered content is transferred and applied on the target machine.

This matters because:

- Target machines **do not need Jinja2 installed** just to receive a file from the `template` module. In a standard Linux setup, Ansible modules may still require **Python** on the managed node.
- An expression using `lookup(...)` or reading environment variables via lookup may execute on the **control node**, rather than automatically reading files or environment variables on the managed node.
- The same template is rendered **per-host context**: values from `group_vars`, `host_vars`, facts, and special variables can differ.

## 2. Three Basic Jinja2 Delimiters

| Syntax | Role | Example |
| --- | --- | --- |
| `{{ expression }}` | Evaluates an expression and inserts its value into the output | `{{ app_port }}` |
| `{% statement %}` | Template control statements such as `if`, `for` | `{% if app_enabled %}` |
| `{# comment #}` | Template comment, omitted from the output | `{# Author note #}` |

Example:

```jinja2
{# Generate info for each host #}
Node: {{ inventory_hostname }}
{% if app_enabled %}
Application: enabled
{% else %}
Application: disabled
{% endif %}
```

If `app_enabled` is boolean `true` and the hostname is `web01`, the rendered content will be equivalent to:

```text
Node: web01
Application: enabled
```

Jinja2 also supports attribute access, dictionary keys, operators, and filters. However, what is allowed in a given spot also depends on the **Ansible context**: an expression placed inside `when` follows different syntax rules than an expression inside plain template text.

### 2.1. Accessing Dictionaries and Lists

Suppose you have the variable:

```yaml
app:
  name: edge-api
  http:
    port: 8080
  backends:
    - api01
    - api02
```

Common expressions:

```jinja2
{{ app.name }}
{{ app['http']['port'] }}
{{ app.backends[0] }}
{{ app.backends | length }}
```

The results, in order, are `edge-api`, `8080`, `api01`, and `2`. For keys with special names, names that collide with dictionary methods, or data from external sources, bracket access `dict['key']` is usually clearer than `dict.key`.

Avoid accessing a potentially missing key without a fallback policy. If data is required to run the service, **fail with an error and validate the schema** rather than silently substituting an arbitrary value.

## 3. How Do Jinja2 Expressions in Playbooks Differ from Template Files?

Jinja2 is used at two common levels.

### 3.1. Expression Level: Generating Values for Task Parameters

Example playbook with variables:

```yaml
---
- name: Demonstrate dynamic values in tasks
  hosts: web
  gather_facts: false
  vars:
    deployment_environment: dev
  tasks:
    - name: Create directory for the environment
      ansible.builtin.file:
        path: "/srv/apps/{{ deployment_environment }}"
        state: directory
        mode: "0755"
      become: true

    - name: Display node name
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
```

Here, `path` and `msg` are **module parameters**, which Ansible renders into strings containing the values for the current host. There is no need to create a `.j2` file for just a couple of values like this.

Quote YAML values that begin with `{{ ... }}`:

```yaml
# Correct, parseable by YAML:
dest: "{{ app_directory }}/config.yml"
```

If an expression at the start of a value is left unquoted, the YAML parser may interpret the `{` characters as YAML syntax and raise an error. Inside filenames or complex strings, quoting also helps readers see the boundaries of the value.

### 3.2. Template Level: Generating Complete Configuration File Content

For longer configuration files, the appropriate module is `ansible.builtin.template`:

```yaml
- name: Render application configuration
  ansible.builtin.template:
    src: app-config.json.j2
    dest: /etc/myapp/config.json
    owner: root
    group: root
    mode: "0644"
```

In this example, `src` is the template source that Ansible locates on the **control node** according to playbook/role path rules; `dest` is the file path created on the **managed node**.

Comparison:

| Need | Common Approach |
| --- | --- |
| Paths, package names, messages, task conditionals | Jinja2 expressions in the playbook |
| Files with identical content on all hosts, no variable substitution | `ansible.builtin.copy` |
| Longer files with host/environment-specific values, using `if` or `for` | `ansible.builtin.template` with a `.j2` file |
| Generating structured YAML/JSON data from a dictionary | Template combined with serialization filters like `to_json`/`to_nice_yaml` |

The `.j2` file extension is a **naming convention** for readability, not a syntactic requirement for the `template` module to work. Using this extension helps reviewers recognize that the file will be rendered before being copied to hosts.

## 4. Filters, Tests, and Data Transformations

A **filter** takes the value on the left of `|` and transforms, formats, or selects from it. A **test** checks a condition using `is` or `is not`.

| Expression | Meaning | Notes |
| --- | --- | --- |
| `{{ app_name | upper }}` | Converts string to uppercase | Suitable for display labels; rarely used arbitrarily for service names |
| `{{ app_port | int }}` | Converts value to integer | Requires valid range checks; not a substitute for full validation |
| `{{ backends | length }}` | Counts elements | Ensure input is a list or a type with a meaningful length |
| `{{ labels | join(',') }}` | Joins elements into a single string | Element order matters |
| `{{ timeout | default(30) }}` | Uses `30` when variable is undefined | Does not automatically replace defined `0` or `false` |
| `{{ app_enabled | bool }}` | Converts to boolean using Ansible rules | Useful if variable comes from a string source; ensure consistent data sources |
| `{{ app_config | to_nice_yaml }}` | Renders data as YAML | Watch target file permissions and sensitive information |
| `{{ app_name | to_json }}` | Serializes into a valid quoted/escaped JSON string | Ideal for generating JSON; prevents errors when names contain quotes |
| `app_port is defined` | Checks whether a variable has a defined value | Used in `when` or `assert` |
| `app_enabled is boolean` | Checks whether the data type is boolean | Suitable for schema checks before writing files |

Example:

```yaml
vars:
  app_name: edge-api
  app_port: 8080
  app_enabled: true

tasks:
  - name: Print message using filters
    ansible.builtin.debug:
      msg: "{{ app_name | upper }}:{{ app_port | int }}"

  - name: Check that port is within valid range
    ansible.builtin.assert:
      that:
        - app_port is number
        - app_port >= 1
        - app_port <= 65535
```

The snippet above illustrates the `vars`/`tasks` sections of a play; to run it in practice, place it inside a play with `hosts`. Type-casting filters **do not replace type and range validation**. For instance, `int` can accept unexpected input; use `assert` when configuration must adhere to a strict schema.

### 4.1. `default` and Empty Values Are Not the Same

```jinja2
{{ optional_timeout | default(30) }}
{{ optional_timeout | default(30, true) }}
```

- With the default `default(30)`, the fallback value is used if the variable is **undefined**.
- With `default(30, true)`, *falsy* values such as `0`, `false`, or an empty string can also be replaced with `30`.

In infrastructure configuration, `0` or `false` sometimes carries a very specific meaning, such as **disabling** a feature. Therefore, do not pass the second parameter `true` if you want to preserve valid declared values.

### 4.2. `when` Conditionals Do Not Need `{{ }}`

In playbooks, conditionals are evaluated directly as Jinja2 expressions:

```yaml
- name: Run only when the feature is enabled
  ansible.builtin.debug:
    msg: "Application is enabled"
  when: app_enabled | bool
```

Avoid writing:

```yaml
# Discouraged: putting {{ }} inside when
when: "{{ app_enabled }}"
```

`when` is a conditional evaluation field, so writing `when: app_enabled | bool` directly is clearer and avoids warnings such as "conditional statements should not include jinja2 templating delimiters".

Similarly, `failed_when`, `changed_when`, and several other conditional fields take expressions directly; check the context of each keyword instead of putting `{{ }}` everywhere.

## 5. `if` and `for` Statements in Templates

A template file can branch or generate multiple lines from a list.

Suppose the data is:

```yaml
web_enabled: true
web_backends:
  - host: 10.10.1.11
    port: 8080
  - host: 10.10.1.12
    port: 8080
```

Illustrative template `upstream.conf.j2`:

```jinja2
{% if web_enabled %}
upstream app_backend {
{% for backend in web_backends %}
    server {{ backend.host }}:{{ backend.port }};
{% endfor %}
}
{% else %}
# Backends disabled per environment configuration
{% endif %}
```

Result when `web_enabled=true`:

```nginx
upstream app_backend {
    server 10.10.1.11:8080;
    server 10.10.1.12:8080;
}
```

This is an **illustrative Nginx configuration snippet**, not a complete Nginx file or standalone runnable site config. When deploying to a real application, verify the include location, syntax, upstream name, ports, DNS, and service reload requirements.

Avoid pushing too much business logic into `if`/`for` inside templates. If conditionals are deeply nested or require complex data merging, normalize and validate the data in variables/tasks, and let the template focus on its primary role of **rendering**.

### 5.1. Controlling Whitespace and Blank Lines

Jinja2 supports `-` markers on block boundaries, for example:

```jinja2
{% for item in items -%}
name={{ item }}
{% endfor -%}
```

The `-` marker trims whitespace/newlines around the corresponding positions. Ansible's `template` module normally exposes `trim_blocks` and `lstrip_blocks` options; whitespace handling can affect the actual contents of the configuration.

For YAML, JSON, Nginx, or other whitespace-sensitive formats, **do not guess with whitespace control**: it can merge two lines together or break indentation. Inspect the rendered file, use `--diff` on non-sensitive data, and validate syntax using the application's own tool.

## 6. Hands-on Lab: One JSON Template for Multiple Web Servers

Goal: use one `app-config.json.j2` file to generate JSON configurations for two Ubuntu hosts, where `node` comes from inventory and the remaining fields come from `web` group variables. The example only creates demo files and does not alter the system configuration of any running application.

### 6.1. Project Structure

```text
ansible-jinja-demo/
├── inventories/
│   └── dev/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
└── playbooks/
    ├── site.yml
    └── templates/
        └── app-config.json.j2
```

You need a control node with Ansible installed; two test Ubuntu/Debian machines with SSH access, compatible Python 3, and a `deploy` account allowed to use `sudo`. Replace the documentation IPs in the example with real addresses.

File `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.31
          ansible_user: deploy
        web02:
          ansible_host: 192.0.2.32
          ansible_user: deploy
```

Addresses `192.0.2.31` and `192.0.2.32` belong to a documentation IP range and do not represent real reachable hosts.

File `inventories/dev/group_vars/web.yml`:

```yaml
---
deployment_environment: dev
app_name: edge-api
app_port: 8080
app_enabled: true
app_backends:
  - name: primary
    address: 10.20.0.11
  - name: secondary
    address: 10.20.0.12
```

These variables apply to the entire `web` group, while the special variable `inventory_hostname` differs between `web01` and `web02`.

### 6.2. Writing the Template File

Create `playbooks/templates/app-config.json.j2`:

```jinja2
{
  "app": {{ app_name | to_json }},
  "environment": {{ deployment_environment | to_json }},
  "listen_port": {{ app_port | int }},
  "enabled": {{ app_enabled | bool | to_json }},
  "node": {{ inventory_hostname | to_json }},
  "backends": {{ app_backends | to_json }}
}
```

Why this is written this way:

1. `to_json` serializes strings, lists, and dictionaries into valid JSON, automatically handling quotes and escapes inside values.
2. `app_port | int` outputs the port as a number, without JSON quotes.
3. `app_enabled | bool | to_json` produces a JSON boolean literal such as `true` or `false`, not the string `"True"`.
4. `inventory_hostname` differentiates per host even when group variables are identical.
5. `app_backends | to_json` serializes the entire list consistently, avoiding trailing comma errors from manual loop-based JSON generation.

**Do not manually write `"app": "{{ app_name }}"` when values may contain quotes or JSON escape characters**. Jinja2 does not automatically make arbitrary strings JSON-safe; using serialization filters intentionally keeps the target file well-formed.

### 6.3. Playbook to Render and Validate JSON

Create `playbooks/site.yml`:

```yaml
---
- name: Generate per-host demo JSON configuration
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Validate required data before rendering
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_port is number
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
          - app_backends is sequence
          - app_backends is not string
        fail_msg: "Configuration variables do not meet requirements"

    - name: Create directory for demo configuration
      ansible.builtin.file:
        path: /etc/ansible-jinja-demo
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render template into JSON configuration
      ansible.builtin.template:
        src: app-config.json.j2
        dest: /etc/ansible-jinja-demo/config.json
        owner: root
        group: root
        mode: "0644"
        validate: "/usr/bin/python3 -m json.tool %s"
```

`assert` checks minimal preconditions before creating the file. It does not validate the structure of each element in `app_backends`; in real deployments, add checks for `name`, `address`, address validity, and other business constraints.

`validate` instructs the `template` module to run the verification command on the **managed node** using a temporary file in place of `%s` before moving the content to `dest`. In this example, `python3 -m json.tool` only verifies that the JSON can be parsed; it **does not verify** whether the fields are supported by a real application. `/usr/bin/python3` must exist on the target host; if Python lives elsewhere, adjust the validation command accordingly. The `template` module manages files declaratively by state, so it normally skips rewriting when content and metadata already match.

### 6.4. Identifying Target Hosts, Checking, and Running

From the `ansible-jinja-demo/` root:

```bash
# Inspect host groups in the inventory.
ansible-inventory -i inventories/dev/hosts.yml --graph

# Check playbook syntax (does not render all runtime values).
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --syntax-check

# Preview which hosts the playbook will target.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-hosts

# Preview changes on web01 where supported by modules.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff

# Apply for real on an authorized test host.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web01

# After verification, apply to the whole web group.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml
```

If the destination directory does not exist yet, `--check` will not actually create the directory and the subsequent `template` task may not simulate fully. That is a check-mode limitation when a later task depends on state created by an earlier task; test for real on a recoverable test host.

### 6.5. Expected Output

On `web01`, the contents of `/etc/ansible-jinja-demo/config.json` will be equivalent to:

```json
{
  "app": "edge-api",
  "environment": "dev",
  "listen_port": 8080,
  "enabled": true,
  "node": "web01",
  "backends": [
    {"name": "primary", "address": "10.20.0.11"},
    {"name": "secondary", "address": "10.20.0.12"}
  ]
}
```

On `web02`, the configuration is similar except the `node` key is `"web02"`. Ansible may write the `backends` JSON on a single line instead of multiple lines as formatted here; an equivalent **data structure** is what matters.

To verify after creation, you can read the file from the host via a dedicated task or connect over SSH through an authorized operational workflow; if you use `ansible.builtin.slurp` to fetch the file to the control node, the returned data is base64-encoded in the result, **not security-encrypted**. Do not print secret file contents into logs.

When re-running the playbook with the same data and no external edits to the file, the `template` task typically reports `ok` because the rendered result has not changed. This demonstrates **idempotence** (controlled repeatability).

## 7. Variables, Precedence, and Effective Data

Templates only see variables in the **host and run context**. A value such as `app_port` may come from role defaults, `group_vars`, `host_vars`, play vars, or extra vars; Ansible resolves conflicts using **variable precedence** rules before using the effective value for rendering.

Example in `inventories/dev/host_vars/web02.yml`:

```yaml
---
app_port: 8081
```

Then `web01` typically uses `8080` from group vars, while `web02` uses `8081` from host-specific vars, assuming no higher-precedence source overrides it. The `app-config.json.j2` template itself stays unchanged.

### 7.1. Do Not Rely on Implicit Dictionary Merging

If a variable is a nested dictionary, such as `app_config.http.port`, redefining the same dictionary name in `host_vars` can replace the entire dictionary from `group_vars` under Ansible's default behavior. Jinja2 **does not automatically restore missing child keys**.

When you want intentional merging, separate source variable names and use a filter:

```jinja2
{{
  app_default_config
  | ansible.builtin.combine(
      app_environment_overrides,
      app_host_overrides,
      recursive=true,
      list_merge='replace'
    )
}}
```

This is an example of **an expression constructing new data**, not advice to enable global merging. Choose `list_merge` according to what the list represents: for a security allowlist, `replace` can be safer than `append` because unintentional appending widens access scope.

### 7.2. Facts, Magic Variables, and Lookups

- `inventory_hostname` reads the host name in the inventory and is available without `gather_facts`.
- `ansible_facts` typically contains data gathered from the managed node; if `gather_facts: false` and no facts are available from another source, accessing OS data may fail.
- Lookup plugins, such as `lookup('ansible.builtin.env', 'MY_SETTING')`, read values from the environment where the lookup runs on the **control node**. They do not directly read environment variables on the target machine.

If a template needs to know the OS or package manager, decide explicitly whether to gather facts or use inventory variables. Do not use `default` to mask all missing-facts errors, as that can cause configurations to be rendered under false assumptions.

## 8. Common Limitations and Pitfalls

### 8.1. Undefined Variables

Example:

```jinja2
Port: {{ service_port }}
```

If `service_port` is not declared, Ansible may raise an undefined variable error during rendering. If the port is required, declare the variable source and use `assert`. If the port is optional, use a clear policy:

```jinja2
Port: {{ service_port | default(8080) }}
```

Do not apply arbitrary default values to secret keys or security-sensitive settings.

### 8.2. Wrong Data Types When Rendering YAML or JSON

Values from inventory may be strings, numbers, booleans, or lists; writing `"{{ app_enabled }}"` in JSON usually produces a **string** instead of a boolean. For JSON, use `to_json` for values that need serialization; for YAML, consider `to_nice_yaml` and check the application's schema.

Where a numeric type must be preserved, validate that the input is a number and serialize it according to the data structure. Using `| int` does not turn invalid input into semantically valid configuration.

### 8.3. Confusing Conditionals with Template Strings

Writing `when: "{{ app_enabled }}"` is discouraged. Better is `when: app_enabled | bool`. Conversely, to insert a value into a `msg` string or file content, use `{{ app_enabled }}` or an appropriate filter.

### 8.4. Output Changes on Every Run

A template that injects the current timestamp or a random number into its output will produce differences on every render, even when the business configuration has not changed. For example, using `{{ lookup('ansible.builtin.pipe', 'date') }}` inside a managed file can make the `template` task continuously report `changed` and trigger handlers unnecessarily.

For configuration files that must remain stable, avoid run-dependent data unless required by design. If build metadata is needed, record a fixed version/commit value for the deployment.

### 8.5. Whitespace Breaking Formatting

Syntax such as `{%- ... -%}` can strip whitespace around blocks. In YAML, Python, Nginx, or other indentation-sensitive files, a small whitespace control mistake can make the file unparseable. Inspect the actual rendered file or use an appropriate `validate` option.

### 8.6. Two Engines Both Using `{{ }}` Syntax

A Jinja2 template sometimes needs to contain literal syntax for Helm, Go templates, or another system, such as `{{ .Values.name }}`. If Ansible tries to render this as Jinja2, it may fail.

In `.j2` files, use a `raw` block to preserve syntax literally:

```jinja2
{% raw %}
{{ .Values.name }}
{% endraw %}
```

The output preserves `{{ .Values.name }}` for the downstream tool to process. Only use `raw` on sections that need to be preserved; Ansible variables inside this block will **not be rendered**.

### 8.7. Secrets and Untrusted Content

Jinja2 **does not automatically protect every output format**. In HTML, you may need to escape data with the `e` filter when inserting user-controlled content into a page. In JSON, use `to_json`. When building shell commands, avoid directly concatenating strings from untrusted data; prefer Ansible modules with structured parameters and input validation.

If a template contains passwords, tokens, private keys, or other secrets, restrict target file permissions (e.g., `mode: "0600"` where appropriate), manage secret sources with Ansible Vault or a secret manager, consider `no_log: true`, and avoid `--diff`/`debug` that exposes contents in CI logs. Vault protects data at rest in encrypted form; once values are decrypted for rendering, both runtime and output files must also be protected.

Also control who can edit templates: templates can invoke filters/lookups within the Ansible environment, so rendering templates from untrusted sources must not be treated as a safe sandbox.

## 9. Checking Changes Before Operating on Many Hosts

A sound DevOps workflow is:

1. Verify the exact **inventory** and set of hosts that will receive the configuration, especially with dynamic inventories pulling hosts from cloud/APIs.
2. Check **playbook syntax**, required variables, and data schemas.
3. Preview changes with `--check --diff` when modules support it and the output contains no secrets.
4. Run for real on **a single test host**, verifying that the rendered file has valid syntax and the application can read the configuration.
5. Once results are satisfactory, roll out to a small group and verify idempotence on a subsequent run.

```mermaid
flowchart LR
    A["Inventory / host variables"] --> B["Render Jinja2 per host"]
    B --> C["Validate data syntax"]
    C --> D["Apply template"]
    D --> E["Verify functionality and live configuration"]
    E --> F["Expand rollout in batches"]
```

**Distinguishing three verification layers:**

| Layer | Example Tools | What It Proves |
| --- | --- | --- |
| Playbook parsing | `ansible-playbook --syntax-check` | Certain syntax/structural errors and static references |
| Data rendering | `ansible.builtin.template`, `assert`, `validate` | Variables render and the target file meets certain formatting/schema checks |
| System behavior | Service checks, APIs, logs, health checks | Whether the application actually operates according to operational goals |

`--syntax-check` does not fully render all template files with runtime values, and a valid JSON file does not guarantee the port or backend is right. For production configurations, these three verification layers complement one another.

## 10. Practice Exercises

**Exercise 1 — Distinguishing Syntax.** In a `.j2` file, how do `{{ app_name }}`, `{% if app_enabled %}`, and `{# note #}` differ? Which parts appear in the output?

**Exercise 2 — Conditionals.** A playbook has the variable `app_enabled: false`. Write a `when` clause to run the task only when that variable is true. Why do you not need `{{ }}` in `when`?

**Exercise 3 — Default Values.** Given `retry_count: 0`, state the difference between `retry_count | default(3)` and `retry_count | default(3, true)`. Which case can distort configuration meaning?

**Exercise 4 — Per-Host Template.** With `web01` and `web02` both in the `web` group, use `inventory_hostname` and `app_port` to generate a JSON snippet with keys `node` and `port`. If `web02` has `host_vars` setting port `8081`, how does the output differ between the two hosts?

**Exercise 5 — Generating a File with a Loop.** Given variable `app_backends` as a list of two dictionaries containing `host` and `port`, write a Jinja2 loop generating `server IP:PORT;` lines, then list the checks required before putting this snippet into a real Nginx configuration.

**Exercise 6 — Protecting Secrets.** A template creates a file containing an API token. Explain how to manage the variable, target file permissions, and logs during reviews or `--diff` runs.

**Exercise 7 — Idempotence.** A `template` task reports `changed` on every run even though variables in Git have not changed. Identify potential causes such as unstable runtime data, manual file edits, or whitespace differences; propose how to investigate.

**Reference Answers:** (1) expression inserts a value, statement controls rendering, comment is stripped from output. (2) `when: app_enabled | bool`. (3) the first preserves `0`, the second turns it into `3`; wrong if `0` means disabling retries. (4) `node` differs by inventory name, `port` differs because host vars take precedence over group vars. (5) use `{% for ... %}` and `{{ ... }}`, verify syntax and reload/handler per workflow. (6) Vault/secret manager, strict file permissions, `no_log`, and avoiding diffing secrets. (7) check input values, rendered file, and actual changes on the host.

## Summary

Jinja2 lets Ansible combine **reusable configuration logic** with **per-host and per-environment data**. Jinja2 expressions compute values for module parameters and conditionals, while `.j2` files combined with `ansible.builtin.template` generate complete configuration content. Use filters, tests, `if`, and `for` deliberately; serialize data for the target output format, control variables and whitespace, and verify both the rendered file and application postconditions. When organized across inventory, playbooks, roles, and collections, this approach helps DevOps teams reduce configuration duplication, preview changes before execution, and operate many servers consistently.
