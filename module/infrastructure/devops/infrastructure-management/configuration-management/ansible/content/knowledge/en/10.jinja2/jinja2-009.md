# Writing Jinja2 Templates with Loops, Conditionals, and Whitespace Control in Ansible

## 1. Why Do Configuration Templates Need Both Logic and Formatting?

In Ansible, **Jinja2** is the engine that builds content from variables to generate configuration files, messages, paths, or task arguments. When infrastructure spans multiple hosts, roles, and environments, a single template can produce distinct outputs depending on inventory, facts, and variables supplied at runtime.

Suppose a group of reverse-proxy hosts needs backend configurations. Test environments have two backends, production has more, and some backends must temporarily stop receiving traffic. We want one template to:

- **Loop** over the list of permitted servers.
- **Branch** on attributes such as `enabled`, `backup`, or `weight`.
- **Control newlines, indentation, and whitespace** so generated files remain valid configs and produce clean diffs.

A key responsibility of the template author is producing **exact output content**. A template with right logic but extra or missing newlines can yield invalid configuration, concatenate separate lines together, or produce noisy diffs when only one variable changes.

In Ansible, `ansible.builtin.template` typically reads a `.j2` template on the **control node**, evaluates Jinja2 in the variable context of each target host, and transfers the resulting content to the managed node. This lets playbooks and roles apply consistent configurations across many machines.

## 2. Jinja2 Syntax to Know First

| Syntax | Role | Example |
|---|---|---|
| `{{ expression }}` | Evaluates expression and inserts value into output | `{{ app_name }}` |
| `{% statement %}` | Control flow, assignments, or loops | `{% if enabled %}` |
| `{# comment #}` | Note solely for template authors | `{# Do not edit manually #}` |
| `variable \| filter` | Transforms data before rendering | `{{ servers \| length }}` |
| `value is test` | Tests condition or state of a value | `node.weight is defined` |
| `{%- ... %}` and `{{- ... }}` | Strips whitespace **before** the tag | Used when joining content |
| `{% ... -%}` and `{{ ... -}}` | Strips whitespace **after** the tag | Prevents extra newlines; use carefully |

Simple example:

~~~jinja2
# config for {{ app_name }}
{% if service_enabled %}
enabled=true
{% else %}
enabled=false
{% endif %}
~~~

Assuming `app_name: api` and `service_enabled: true`, the expected output is:

~~~ini
# config for api
enabled=true
~~~

`{% ... %}` tags only control rendering; they never appear in the rendered config file themselves. `{# ... #}` comments also disappear, unlike real configuration comments such as `# config for api`.

> **Distinguish two layers:** the playbook YAML holds data and tasks; the `.j2` template is where Jinja2 builds a text file. For `ansible.builtin.template`, the rendered text becomes the target file; Ansible does not automatically understand the syntax of the target application receiving that file.

## 3. `for` Loops: From Lists to Multi-Line Configuration

### 3.1. Looping Over a List

Given data:

~~~yaml
backend_hosts:
  - api-01
  - api-02
  - api-03
~~~

Template:

~~~jinja2
{% for host in backend_hosts %}
server={{ host }}
{% endfor %}
~~~

When rendered with `ansible.builtin.template`'s default `trim_blocks: true`, output:

~~~ini
server=api-01
server=api-02
server=api-03
~~~

The `host` variable only has meaning inside each iteration. Do not expect a variable assigned inside a loop to automatically retain a usable value outside the loop.

### 3.2. Accessing Dictionary Elements

In real configurations, a backend usually has multiple attributes:

~~~yaml
backends:
  - host: 10.10.1.11
    port: 8080
    enabled: true
  - host: 10.10.1.12
    port: 8081
    enabled: true
~~~

Template:

~~~jinja2
{% for backend in backends %}
server {{ backend.host }}:{{ backend.port }};
{% endfor %}
~~~

Output:

~~~nginx
server 10.10.1.11:8080;
server 10.10.1.12:8081;
~~~

`backend.host` accesses the key when the structure is a dictionary with valid identifier keys. You can write `backend['host']` to make key access explicit. Numeric values such as `port: 8080` are rendered as text when written to the file.

### 3.3. Variables Available Inside a Loop

Jinja2 exposes a `loop` object inside `for` blocks:

| Variable | Meaning |
|---|---|
| `loop.index` | Current iteration, starting at **1** |
| `loop.index0` | Current iteration, starting at **0** |
| `loop.first` | `true` on the first element |
| `loop.last` | `true` on the last element |
| `loop.length` | Total number of items in the loop |
| `loop.revindex` | Reverse iteration count, ending at 1 |

Example:

~~~jinja2
{% for host in backend_hosts %}
{{ loop.index }}. {{ host }}{% if not loop.last %},{% endif %}
{% endfor %}
~~~

Output:

~~~text
1. api-01,
2. api-02,
3. api-03
~~~

`loop.last` is useful when inserting separators only between items. When merely joining a simple list, `{{ backend_hosts | join(', ') }}` is usually shorter and less prone to newline bugs.

### 3.4. `for ... else` When There Are No Items

Jinja2 supports an `else` branch on loops:

~~~jinja2
{% for server in backends if server.enabled %}
server={{ server.host }}
{% else %}
# No enabled backends
{% endfor %}
~~~

The `else` branch runs when **zero elements are iterated**, including after inline `if` filtering in the `for` header. Standard Jinja2 has no `break` statement in loops, so do not reason about `for ... else` as you would in a language with `break` like Python.

For applications requiring at least one backend, printing only a comment can produce an invalid config. **Validate variables with `ansible.builtin.assert` before rendering**, rather than treating `else` as a deployment readiness check.

## 4. Conditionals `if`, `elif`, `else`, and Variable Checks

A template can choose content based on environment:

~~~jinja2
{% if deployment_env == 'prod' %}
log_level=warn
{% elif deployment_env == 'staging' %}
log_level=info
{% else %}
log_level=debug
{% endif %}
~~~

Input variable:

~~~yaml
deployment_env: staging
~~~

Generates:

~~~ini
log_level=info
~~~

Conditions can combine `and`, `or`, `not`, `in`, and comparison operators. For example:

~~~jinja2
{% if backend.enabled and deployment_env in ['staging', 'prod'] %}
server={{ backend.host }}
{% endif %}
~~~

### 4.1. Checking Whether a Variable Exists

For heterogeneous data, define explicit defaults:

~~~jinja2
{% if backend.weight is defined %}
weight={{ backend.weight }}
{% endif %}
~~~

Or:

~~~jinja2
port={{ backend.port | default(8080) }}
~~~

`default(8080)` substitutes a value when the variable is **undefined**. By default, it does not replace `false`, empty strings, `0`, or `None`. Passing `default(8080, true)` also replaces *falsey* values, which can mask bad data or meaningful `false` booleans.

### 4.2. Real Booleans vs. Boolean-Looking Strings

In YAML:

~~~yaml
feature_enabled: false
feature_as_text: "false"
~~~

`feature_enabled` is boolean false; `feature_as_text` is a non-empty string. In Jinja2 expressions, testing `"false"` directly evaluates as **truthy**.

Therefore, store and pass properly typed data right from inventory/`group_vars`/role defaults. If external sources supply strings, convert and validate them explicitly before passing them into templates.

### 4.3. Inline `if` on the Same Line

For an Nginx upstream:

~~~jinja2
server {{ backend.host }}:{{ backend.port }}{% if backend.backup | default(false) %} backup{% endif %};
~~~

If `backup: true`, the line becomes:

~~~nginx
server 10.10.1.12:8081 backup;
~~~

If `backup: false`, the line becomes:

~~~nginx
server 10.10.1.12:8081;
~~~

Because the conditional stays **on the same line**, no minus markers are needed to strip newlines. This style also avoids leaving an empty line when the conditional branch is skipped.

## 5. Controlling Whitespace: Why Rendered Files Differ from What You Expect

Template whitespace includes spaces, tabs, and newlines. Jinja2 processes whitespace according to environment rendering settings and control markers placed inside tags.

### 5.1. `trim_blocks` and `lstrip_blocks`

Two key options:

| Option | When `true` | When `false` |
|---|---|---|
| `trim_blocks` | Removes the first newline immediately following a **block tag** | Keeps that newline, potentially creating blank lines |
| `lstrip_blocks` | Strips leading spaces/tabs before a **block tag** at the start of a line, when eligible | Preserves that leading indentation |

In `ansible.builtin.template`, the typical defaults are `trim_blocks: true` and `lstrip_blocks: false`. Keep this in mind when comparing with plain Jinja2 docs, because other Jinja2 environments may use different defaults.

Suppose the template is:

~~~jinja2
start
{% if enabled %}
line=on
{% endif %}
end
~~~

With `enabled: true` and `trim_blocks: true`, output is normally:

~~~text
start
line=on
end
~~~

If `trim_blocks: false`, newlines after block tags remain and can insert blank lines:

~~~text
start

line=on

end
~~~

**How to remember:** `trim_blocks` handles the newline right *after* a block tag; `lstrip_blocks` handles spaces/tabs *before* a block tag. They are not two names for the same operation.

### 5.2. Setting Whitespace Rules Directly Inside an Ansible Template

You can configure options on the first line of a `.j2` file:

~~~jinja2
#jinja2: trim_blocks: True, lstrip_blocks: False
upstream {{ upstream_name }} {
{% for backend in backends %}
    server {{ backend.host }}:{{ backend.port }};
{% endfor %}
}
~~~

The `#jinja2: ...` line is a **special directive** interpreted by Ansible's template module, not a literal comment written to the target file. You can also set `trim_blocks` and `lstrip_blocks` on the `ansible.builtin.template` task itself when needed.

When changing defaults for an entire file, re-check deeply indented sections such as YAML, Nginx, or application configs. Enabling `lstrip_blocks` can strip indentation relied upon in special blocks.

### 5.3. Minus Signs `-` Inside Delimiters

In `{{- expression }}` or `{%- statement %}`, a minus right **after the opening delimiter** trims whitespace to the left of the tag. In `{{ expression -}}` or `{% statement -%}`, a minus right **before the closing delimiter** trims whitespace to the right of the tag.

Compare:

~~~jinja2
A {{ 'B' }} C
~~~

producing:

~~~text
A B C
~~~

Whereas:

~~~jinja2
A {{- 'B' -}} C
~~~

produces:

~~~text
ABC
~~~

A `-` can delete **newlines as well**, not just a single space. This is a common reason two separate config lines suddenly fuse into one invalid line.

### 5.4. When Should You Use Minus Markers?

One sensible case is building a single line from multiple items:

~~~jinja2
backends:{% for name in backend_hosts %} {{ name }}{% endfor %}
~~~

Output:

~~~text
backends: api-01 api-02 api-03
~~~

That builds a short inline list, though when merely joining a list, `{{ backend_hosts | join(' ') }}` is easier to read.

When you need to remove whitespace at exact boundaries, apply minus signs deliberately:

~~~jinja2
{% for host in backend_hosts -%}
{{ host }}{% if not loop.last %},{% endif %}
{%- endfor %}
~~~

With the three-host list from Section 3, this block produces:

~~~text
api-01,api-02,api-03
~~~

Do not add `{%-` and `-%}` to every tag out of habit; doing so can strip required newlines. For multi-line config files, it is usually better to **place block tags at column 1 with `trim_blocks: true`**, then add minus markers only where verified against actual output.

## 6. Complete Example: Generating an Nginx Upstream File from a Backend List

We will build a lab that only **renders to a local file** on the control node. This lets you inspect loops, conditionals, and whitespace without deploying to a live Nginx instance.

### 6.1. Directory Layout

~~~text
ansible-jinja-demo/
├── render.yml
└── templates/
    └── upstream.conf.j2
~~~

### 6.2. Playbook `render.yml`

~~~yaml
---
- name: Render upstream config on control node
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    upstream_name: api_backend
    upstream_servers:
      - host: 10.10.1.11
        port: 8080
        enabled: true
        weight: 2
        backup: false
      - host: 10.10.1.12
        port: 8080
        enabled: true
        backup: true
      - host: 10.10.1.13
        port: 8080
        enabled: false
        backup: false

  tasks:
    - name: Verify at least one backend is enabled
      ansible.builtin.assert:
        that:
          - (upstream_servers | selectattr('enabled', 'equalto', true) | list | length) > 0
        fail_msg: "No backends are enabled"

    - name: Render sample upstream file
      ansible.builtin.template:
        src: templates/upstream.conf.j2
        dest: "{{ playbook_dir }}/upstream-rendered.conf"
        mode: '0644'
~~~

Every element declares `enabled` as a true boolean, so `selectattr('enabled', 'equalto', true)` accurately identifies active items. In real projects, also validate types and bounds of `host`, `port`, `weight`, and `upstream_name`.

### 6.3. Template `templates/upstream.conf.j2`

~~~jinja2
#jinja2: trim_blocks: True, lstrip_blocks: False
# Generated by Ansible. Do not edit manually.
upstream {{ upstream_name }} {
{% for backend in upstream_servers if backend.enabled %}
    server {{ backend.host }}:{{ backend.port }}{% if backend.weight is defined %} weight={{ backend.weight }}{% endif %}{% if backend.backup | default(false) %} backup{% endif %};
{% endfor %}
}
~~~

Note three details:

1. `for ... if backend.enabled` filters items before emitting a line. The third backend with `enabled: false` is skipped.
2. `backend.weight is defined` appends `weight=2` only when `weight` exists in the data, avoiding an empty weight option.
3. `backend.backup | default(false)` appends `backup` only for standby backends. Because the `if` branches sit on the same line, they add no blank lines.

### 6.4. Expected Output After Rendering

~~~nginx
# Generated by Ansible. Do not edit manually.
upstream api_backend {
    server 10.10.1.11:8080 weight=2;
    server 10.10.1.12:8080 backup;
}
~~~

The output omits `10.10.1.13`; `server` lines keep four-space indentation and trailing `;` per Nginx syntax. No extra blank lines appear between the two servers thanks to `trim_blocks: True` and tag placement.

These IPs are sample data; the rendered file is purely for learning Jinja2. To use it with real Nginx, include the upstream block in a valid Nginx site configuration and validate the complete application config.

### 6.5. Running and Inspecting the Output File

Run inside `ansible-jinja-demo` on a machine with Ansible:

~~~bash
# Preview potential changes without writing the file
ansible-playbook -i 'localhost,' -c local render.yml --check --diff

# Actually create upstream-rendered.conf in the project directory
ansible-playbook -i 'localhost,' -c local render.yml

# Inspect the exact rendered text
cat upstream-rendered.conf
~~~

`--check` previews within module limits; `--diff` shows differences between the existing file and the proposed output. A second run with identical variables and template reports no change for `template`, because the target file already matches.

To check only the playbook's YAML syntax, run:

~~~bash
ansible-playbook -i 'localhost,' render.yml --syntax-check
~~~

Playbook syntax checking does not replace rendering and validating the generated config content.

## 7. Combining Loops and Conditionals in Other Scenarios

### 7.1. Printing One Line Based on Each Server's State

~~~yaml
servers:
  - name: alpha
    enabled: true
  - name: beta
    enabled: false
~~~

~~~jinja2
{% for server in servers %}
{% if server.enabled %}
active={{ server.name }}
{% else %}
disabled={{ server.name }}
{% endif %}
{% endfor %}
~~~

Output:

~~~ini
active=alpha
disabled=beta
~~~

Because each branch outputs a line, this suits report-style configuration. If only enabled servers are needed, filtering in the `for` statement keeps the template shorter.

### 7.2. Stable Ordering to Avoid Unnecessary Diffs

When data comes from dynamic inventory or APIs, item order can shift between runs even when membership is unchanged. For a list of dictionaries with a `name` key, sort first:

~~~jinja2
{% for service in services | sort(attribute='name') %}
service={{ service.name }}
{% endfor %}
~~~

For a dictionary with string keys, use `dictsort`:

~~~jinja2
{% for item in service_ports | dictsort %}
{{ item[0] }}={{ item[1] }}
{% endfor %}
~~~

Stable sorting prevents file diffs caused merely by changing source ordering. However, if ordering **carries meaning** in the target application (such as ordered firewall rules), never sort arbitrarily.

### 7.3. Nested Loops

Suppose an application has multiple clusters, each with a server list:

~~~yaml
clusters:
  - name: east
    members: [east-01, east-02]
  - name: west
    members: [west-01]
~~~

~~~jinja2
{% for cluster in clusters %}
[{{ cluster.name }}]
{% for member in cluster.members %}
server={{ member }}
{% endfor %}
{% endfor %}
~~~

Output:

~~~ini
[east]
server=east-01
server=east-02
[west]
server=west-01
~~~

Inside the inner loop, `loop` refers to the **innermost** loop. If you need outer loop metadata, assign `{% set outer_loop = loop %}` before starting the inner loop; do not assume inner `loop.index` tracks cluster index.

## 8. Whitespace Mistakes That Commonly Cause Incidents

| Post-Render Symptom | Possible Cause | Fix |
|---|---|---|
| Blank lines between every config line | Trailing newline kept after block tag when `trim_blocks: false` | Set `trim_blocks: true` or adjust tag placement |
| Unexpected leading spaces on config lines | Spaces before block tag kept when `lstrip_blocks: false` | Put tags at column 1 or configure `lstrip_blocks` appropriately |
| Two directives merged onto one line | `{%-` or `-%}` deleted a needed newline | Remove minus markers at line-break boundaries |
| Missing space between options | `if`/`else` branch did not emit explicit whitespace | Include spaces inside the conditional branch content |
| Trailing comma on the last element | Printed separator on every iteration | Use `loop.last` or the `join` filter |
| Template errors on undefined variable | Input data missing a key | Check with `is defined` or `default` when justified |
| String `"false"` enters `if` branch | Value stored as string instead of boolean | Normalize types in inventory/vars |
| No enabled backends yet file still renders | Loop skipped all items | Use `assert` to enforce preconditions |
| Diff changes only due to line order | Data source returns unstable ordering | Sort when order is not semantically significant |
| Jinja2 comment line appears unexpectedly | Confused `{# ... #}` with target format comments | Distinguish template comments from config comments |

### Inspecting Whitespace by Viewing Bytes/Lines

In many editors, trailing spaces, tabs, and blank lines are hard to spot. On Unix systems, you can inspect control characters on an authorized test file:

~~~bash
sed -n 'l' upstream-rendered.conf
~~~

This reveals line endings and escaped control characters. `git diff --check` can also catch whitespace issues in Git-tracked files. Still, clean whitespace warnings **do not prove** that Nginx or target application syntax is valid.

## 9. Separating Data Processing from Template Formatting

When templates accumulate deeply nested conditionals, readability and maintenance suffer. A clean design normalizes data in the playbook/role first and keeps the template focused on presentation.

For instance, build the enabled backend list with an Ansible filter:

~~~yaml
- name: Select enabled backends
  ansible.builtin.set_fact:
    enabled_backends: >-
      {{
        upstream_servers
        | selectattr('enabled', 'equalto', true)
        | list
      }}
~~~

And keep the template clean:

~~~jinja2
{% for backend in enabled_backends %}
server {{ backend.host }}:{{ backend.port }};
{% endfor %}
~~~

If a list is used only once, filtering inline in the template is fine. If multiple templates and tasks share the same backend set, centralizing the transformation avoids duplicated logic.

Avoid overusing `set_fact` for tiny transformations: `set_fact` creates host-scoped variables with their own precedence/lifetime rules. Consider direct Jinja2 filters or role variables derived from a single source of truth.

### Per-Host Data Still Belongs to Each Host

When using `ansible.builtin.template` in a play targeting `hosts: web`, the same `.j2` file renders separately with each host's `hostvars`, `group_vars`, and facts. For example:

~~~jinja2
# Config for inventory host {{ inventory_hostname }}
{% if ansible_facts['os_family'] == 'Debian' %}
package_name=nginx
{% else %}
package_name=requires-review
{% endif %}
~~~

This example requires gathered facts. `inventory_hostname` is the host's logical inventory name, while `ansible_facts['os_family']` is collected from that target host. Even though Jinja2 evaluates expressions on the control node, `ansible_facts` still describes the managed host, not the control node's OS.

## 10. Special Characters, Target Syntax, and Security

### Not Every Output Shares the Same Syntax

A template producing Nginx, INI, JSON, or YAML must obey the **target format's** syntax rules. Jinja2 does not automatically escape values for every configuration language.

For instance, when emitting a JSON string from a variable that might contain quotes or newlines, use the proper filter:

~~~jinja2
{"service": {{ service_name | to_json }}}
~~~

If `service_name` contains special characters, `to_json` emits a valid JSON string literal. Do not wrap a variable in literal quotes and concatenate unescaped data.

### When You Must Print Literal Jinja2 Braces

Sometimes output must preserve literal `{{ variable }}` for another downstream system to evaluate. Use a `raw` block:

~~~jinja2
{% raw %}
upstream_name={{ upstream_name }}
{% endraw %}
~~~

This preserves the inner expression verbatim instead of having Ansible evaluate it. Use `raw` only around sections that genuinely require literal Jinja2 syntax.

### Protecting Sensitive Data During Rendering

- Store passwords, tokens, and keys in Ansible Vault or a controlled secret manager; avoid hardcoding them in templates or Git.
- For destination files containing secrets, use strict file permissions—typically tighter than the `0644` shown in public config examples.
- Restrict `--diff`, `debug`, and verbose logging whenever rendered content holds sensitive data; use `no_log: true` on appropriate tasks and protect execution outputs.
- Never allow unvalidated data from inventory or APIs to directly dictate system file paths, command syntax, or security settings.

## 11. Testing Templates Before Wide Rollout

A practical workflow for projects using roles, dynamic inventories, and multiple hosts:

1. **Validate input variables:** confirm lists have the right types, required fields exist, booleans are native booleans, and minimum item counts hold.
2. **Render to a test file:** use `localhost` or a staging environment to inspect the exact generated text.
3. **Check newlines and indentation:** compare against an expected sample and verify `{%-` / `-%}` markers wherever lines could accidentally merge.
4. **Validate target application syntax:** run checkers for Nginx, YAML, JSON, or the target software on valid standalone/testable structures.
5. **Run `--check --diff` on a small host batch:** remember results depend on module support, target file readability, and secret-protection policies.
6. **Deploy and verify live state:** check handlers, service status, and operational behavior after changes.

With `ansible.builtin.template`, the `validate` parameter can verify a temporary file **before replacing the destination file** when you have a check command accepting a `%s` file path placeholder. The command must match the **type of file rendered**: a standalone Nginx `upstream` snippet cannot arbitrarily be validated as a full main Nginx config file.

During testing, verify that two consecutive renders with unchanged inputs produce identical output. If the second run always reports `changed`, check whether the template embeds current timestamps, unstable data, or non-deterministic ordering.

## 12. Exercises for Loops, Conditionals, and Whitespace

Using the `ansible-jinja-demo` project from Section 6:

1. Run `ansible-playbook -i 'localhost,' -c local render.yml --check --diff` and inspect the predicted content.
2. Run without `--check` to generate `upstream-rendered.conf`; verify the `server` line count and trailing semicolons.
3. Change `enabled` on the third backend to `true`. Confirm the file adds one line and backend ordering stays intact.
4. Change `backup` on the second backend to `false`; verify the word `backup` disappears without leaving double spaces.
5. Remove `weight` from the first backend; confirm `is defined` prevents emitting an empty `weight=`.
6. Temporarily change `trim_blocks: True` to `False` in the template header directive and re-render. Compare blank lines between blocks and explain why.
7. Try adding `-%}` at the end of a block tag and observe which newline gets stripped or merged. Restore the template before real use.
8. Set `enabled` to `false` on all backends; confirm the `assert` task blocks rendering an empty upstream config.
9. Add two backends in varying orders, then try `sort(attribute='host')` when ordering has no application significance; compare diff stability.

When authoring Jinja2 in Ansible, separate **input data**, **loop/conditional rules**, and **output formatting**. Use `for` and `if` to describe generated config; apply `trim_blocks`, `lstrip_blocks`, and `-` carefully to control whitespace; and always inspect the **rendered file** and validate application syntax before deploying across many hosts.
