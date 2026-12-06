# Transforming Lists and Dictionaries with map, selectattr, and dict2items

## Lesson Objectives

In an Ansible project, inventories and variable files often contain lists of hosts, lists of services, port configs, tags, or dictionaries mapping service names to parameters. Playbooks do not always need the entire dataset: sometimes you only need the names of enabled services, ports for production services, or a list of key/value pairs to loop over configuration entries.

Jinja2 lets you **transform data right where it is used** instead of writing multiple tasks solely to copy or filter variables. Three essential filters here are:

- `map`: extracts an attribute from each element or applies the same filter to every element.
- `selectattr`: keeps elements whose attribute satisfies a condition.
- `dict2items`: converts a dictionary into a list of items carrying `key` and `value`, suitable for filtering or looping.

After this lesson, you will be able to read and write filter chains, predict the data type after each step, handle missing attributes, validate data before configuring infrastructure, and use the results in `debug`, `assert`, `loop`, or templates.

## 1. Recognizing Input and Output Data Types

Start with two common YAML structures:

```yaml
# List: elements are dictionaries
services:
  - name: api
    port: 8080
    enabled: true
  - name: worker
    port: 9090
    enabled: false
  - name: frontend
    port: 8081
    enabled: true

# Dictionary: service name is the key, config is the value
service_catalog:
  web:
    port: 8080
    enabled: true
  api:
    port: 9000
    enabled: true
  old_worker:
    port: 9010
    enabled: false
```

Both structures can represent similar information, but how you iterate over them differs. In a list, elements are already records; in a dictionary, the service name sits in the **mapping key**, which affects how you filter by values.

| Expression | Input Shape | Logical Result |
| --- | --- | --- |
| `services \| map(attribute='name')` | List of dictionaries | Sequence of names `api, worker, frontend` |
| `services \| selectattr('enabled', 'equalto', true)` | List of dictionaries | Sequence of two records: `api` and `frontend` |
| `service_catalog \| dict2items` | Dictionary | List of `{'key': ..., 'value': ...}` records |
| `service_catalog \| dict2items \| selectattr('value.enabled', 'equalto', true)` | Dictionary converted to list | Two records corresponding to `web` and `api` |
| `... \| list` | Iterable/generator | Concrete list for printing, counting, or passing to tasks |

Transformation diagram:

```text
List of records
   |
   +-- selectattr(...) --> selected records
   |                          |
   |                          +-- map(attribute='name') --> sequence of names --> list
   |
   +-- map(attribute='port') --> sequence of ports --> list

Dictionary name -> config
   |
   +-- dict2items --> list [{key: name, value: config}, ...]
                            |
                            +-- selectattr('value.enabled', ...) --> filtered list
                            |                                       |
                            |                                       +-- items2dict --> dictionary
                            |
                            +-- loop in an Ansible task
```

**Key point to remember:** `map` and `selectattr` in Jinja2 typically return an iterable (iterator/generator), not necessarily a pre-built list. When you need a concrete list to store in a variable, inspect, or measure length, append `| list`. `dict2items` returns a list of dictionaries right after conversion.

The expressions below use short filter names for readability. They correspond to `ansible.builtin.map`, `ansible.builtin.selectattr`, and `ansible.builtin.dict2items` in Ansible.

## 2. Using `map` to Extract Attributes

With `services` above, suppose you want all service names:

```jinja2
{{ services | map(attribute='name') | list }}
```

Expected value:

```yaml
- api
- worker
- frontend
```

`map(attribute='name')` does not mutate the original records. It visits each dictionary and extracts the value of the `name` key/attribute, equivalent to reading `services[0]['name']`, `services[1]['name']`, etc.

Extracting ports:

```jinja2
{{ services | map(attribute='port') | list }}
```

Result equals the list `[8080, 9090, 8081]`. Because the original data stores ports as numbers, the results remain numbers—they are not turned into strings just by passing through `map`.

### Applying a Filter to Each Element with `map`

`map` also has the form `map('filter_name', args...)`. For example, uppercasing the names:

```jinja2
{{ services | map(attribute='name') | map('upper') | list }}
```

Result:

```yaml
- API
- WORKER
- FRONTEND
```

You can also join the names into a string for display messages:

```jinja2
{{ services | map(attribute='name') | join(', ') }}
```

Result: `api, worker, frontend`. Here, `join` already consumes the iterable sequence, so you do not need `| list` in between.

**Avoid confusing the two forms:**

- `map(attribute='name')` extracts the `name` attribute/key from each item.
- `map('upper')` invokes the `upper` filter on each item in the current sequence.

Applying `map('upper')` directly to a list of dictionaries does not produce the expected string format. Usually, extract the name first, then convert case.

### When an Attribute Might Be Missing

Suppose one record lacks `name`. Accessing a missing attribute can make a task fail when the output is consumed. In Jinja2 versions supported by modern Ansible, you can specify a default for missing attributes:

```jinja2
{{ services | map(attribute='name', default='unknown') | list }}
```

However, substituting `unknown` can hide broken inventory data. For host identifiers, resource names, or deployment ports, **enforce required fields with `assert`** rather than silently creating placeholder values.

## 3. Using `selectattr` to Filter by Condition

`selectattr` iterates over a sequence of records, tests an attribute on each record, and keeps only records that pass.

Example selecting enabled services:

```jinja2
{{ services | selectattr('enabled', 'equalto', true) | list }}
```

Equivalent result:

```yaml
- name: api
  port: 8080
  enabled: true
- name: frontend
  port: 8081
  enabled: true
```

In this expression:

- `'enabled'` is the attribute/key name to inspect.
- `'equalto'` is the Jinja2 test name.
- `true` is the boolean value to compare against, not the string `'true'`.
- `| list` turns the filtered sequence into a concrete list for inspection and reuse.

Common predicates:

| Expression | Keeps Elements Where |
| --- | --- |
| `selectattr('enabled', 'equalto', true)` | `enabled` equals boolean `true` |
| `selectattr('environment', 'equalto', 'staging')` | `environment` equals string `staging` |
| `selectattr('port', 'defined')` | Attribute `port` is defined |
| `selectattr('name', 'in', ['api', 'frontend'])` | `name` belongs to the given list |
| `rejectattr('enabled', 'equalto', true)` | Excludes elements where `enabled` equals `true` |

If you write `selectattr('enabled')` without a test name, Jinja2 checks the **truthiness** of the value. That is shorter, yet easily misleads when YAML/API sources contain the string `"false"` (a non-empty string counts as truthy). For data controlling deployment scope, use real booleans and an explicit `equalto` check.

### Filtering First, Then Extracting Names

This is a very common pipeline:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | map(attribute='name')
   | list }}
```

Data flows through three steps:

1. `selectattr` keeps the `api` and `frontend` records.
2. `map` extracts each `name` value.
3. `list` materializes `['api', 'frontend']`.

If you only need the active ports:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | map(attribute='port')
   | list }}
```

Result: `[8080, 8081]`.

**Filter order determines meaning.** If you run `map(attribute='name')` first and `selectattr('enabled', ...)` afterward, the items have already become name strings and no longer have an `enabled` field to filter on. Filter records while all attributes are intact, then extract the needed field.

### Guarding Against Missing Filter Attributes

If `enabled` is optional, first keep only records where the field is defined:

```jinja2
{{ services
   | selectattr('enabled', 'defined')
   | selectattr('enabled', 'equalto', true)
   | map(attribute='name')
   | list }}
```

This skips records lacking `enabled`. If business rules require **every service to declare `enabled`**, use `assert` to reject invalid input instead of silently skipping it.

## 4. Using `dict2items` to Turn a Dictionary into a List of Records

Many infrastructure variable sets are keyed by name:

```yaml
service_catalog:
  web:
    port: 8080
    enabled: true
  api:
    port: 9000
    enabled: true
  old_worker:
    port: 9010
    enabled: false
```

In this layout, `service_catalog` is a dictionary, not a list of records with a `name` field. To loop over name–config pairs or filter by fields inside values, convert the structure with `dict2items`:

```jinja2
{{ service_catalog | dict2items }}
```

Result format:

```yaml
- key: web
  value:
    port: 8080
    enabled: true
- key: api
  value:
    port: 9000
    enabled: true
- key: old_worker
  value:
    port: 9010
    enabled: false
```

Thus, `key` holds the service name, and `value` keeps the corresponding configuration dictionary. `dict2items` **does not filter or alter ports or states**.

### Filtering a Dictionary by Attributes Inside `value`

Now you can filter enabled services:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | list }}
```

The dot in `value.enabled` expresses nested access: checking `enabled` inside the `value` dictionary. The result contains only the two records for `key: web` and `key: api`.

Extracting their names:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | map(attribute='key')
   | list }}
```

Result: `['web', 'api']`. To get their ports:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | map(attribute='value.port')
   | list }}
```

Result: `[8080, 9000]`.

### Renaming `key`/`value` for Clarity

`dict2items` supports `key_name` and `value_name`:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config') }}
```

Elements now have `service` and `config` fields instead of `key` and `value`. Because the field names changed, update the rest of the filter chain accordingly:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config')
   | selectattr('config.enabled', 'equalto', true)
   | map(attribute='service')
   | list }}
```

Result remains `['web', 'api']`. Renaming is helpful when variables are deeply nested and readers might confuse generic `item.value.port` with the business domain concept.

## 5. Using `dict2items` Output in an Ansible `loop`

In an Ansible task, you can iterate directly over the list returned by `dict2items`:

```yaml
tasks:
  - name: Print each service and configured port
    ansible.builtin.debug:
      msg: "service={{ item.key }}, port={{ item.value.port }}"
    loop: "{{ service_catalog | dict2items }}"
    loop_control:
      label: "{{ item.key }}"
```

This `tasks:` snippet belongs inside a play defining `service_catalog`; a full runnable example appears in the practice section below. `loop_control.label` keeps output concise by printing the service name instead of the entire config dictionary on every iteration.

To loop over **only enabled services**:

```yaml
tasks:
  - name: Print active services
    ansible.builtin.debug:
      msg: "{{ item.key }} listens on port {{ item.value.port }}"
    loop: >-
      {{
        service_catalog
        | dict2items
        | selectattr('value.enabled', 'equalto', true)
        | list
      }}
    loop_control:
      label: "{{ item.key }}"
```

`loop` receives the filtered list of items. Use dedicated modules such as `template`, `service`, or `package` when managing real host state; `debug` here is purely for inspecting data.

### Converting Back to a Dictionary with `items2dict`

If you want a dictionary containing only the enabled services, filter first and then apply the inverse filter `items2dict`:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | list
   | items2dict }}
```

Result:

```yaml
web:
  port: 8080
  enabled: true
api:
  port: 9000
  enabled: true
```

`items2dict` expects elements with `key` and `value` fields by default. If you previously renamed them with `key_name='service'` and `value_name='config'`, pass the matching arguments:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config')
   | selectattr('config.enabled', 'equalto', true)
   | list
   | items2dict(key_name='service', value_name='config') }}
```

If an element lacks the expected field names, `items2dict` can raise `KeyError`. If multiple items share the same key after conversion, a mapping cannot hold duplicate keys; detect duplicates before building deployment structures to avoid silently losing values.

## 6. Complete Hands-On Playbook on `localhost`

The `filters-lab.yml` example below is self-contained with sample data and uses only `debug` and `assert` to inspect and verify results. No network inventory, SSH account, or `sudo` privileges are needed.

```yaml
---
- name: Practice map, selectattr and dict2items
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false
      - name: frontend
        port: 8081
        enabled: true

    service_catalog:
      web:
        port: 8080
        enabled: true
      api:
        port: 9000
        enabled: true
      old_worker:
        port: 9010
        enabled: false

  tasks:
    - name: Extract all service names from the list
      ansible.builtin.set_fact:
        all_names: "{{ services | map(attribute='name') | list }}"

    - name: Select names of enabled services
      ansible.builtin.set_fact:
        enabled_names: >-
          {{
            services
            | selectattr('enabled', 'equalto', true)
            | map(attribute='name')
            | list
          }}

    - name: Extract enabled service names from the dictionary
      ansible.builtin.set_fact:
        enabled_catalog_names: >-
          {{
            service_catalog
            | dict2items
            | selectattr('value.enabled', 'equalto', true)
            | map(attribute='key')
            | list
          }}

    - name: Filter dictionary to keep only enabled services
      ansible.builtin.set_fact:
        enabled_catalog: >-
          {{
            service_catalog
            | dict2items
            | selectattr('value.enabled', 'equalto', true)
            | list
            | items2dict
          }}

    - name: Display results
      ansible.builtin.debug:
        msg:
          - "All names: {{ all_names }}"
          - "Enabled names: {{ enabled_names }}"
          - "Enabled catalog names: {{ enabled_catalog_names }}"
          - "Filtered catalog: {{ enabled_catalog }}"

    - name: Verify filter chains produce expected results
      ansible.builtin.assert:
        that:
          - all_names == ['api', 'worker', 'frontend']
          - enabled_names == ['api', 'frontend']
          - enabled_catalog_names == ['web', 'api']
          - enabled_catalog | length == 2
          - enabled_catalog['web']['port'] == 8080
          - "'old_worker' not in enabled_catalog"
        success_msg: Transformations produced expected results

    - name: Iterate over dictionary using dict2items
      ansible.builtin.debug:
        msg: "{{ item.key }} -> {{ item.value.port }}"
      loop: "{{ service_catalog | dict2items }}"
      loop_control:
        label: "{{ item.key }}"
```

Run from the directory containing the file:

```bash
ansible-playbook --version
ansible-playbook filters-lab.yml --syntax-check
ansible-playbook filters-lab.yml
```

On success, `assert` confirms the three original names are `api, worker, frontend`; enabled list is `api, frontend`; and the filtered catalog contains only `web` and `api`. Tasks on localhost only create variables in-memory for the run and print output without configuring real services.

**How to read the output:** inspect each variable `all_names`, `enabled_names`, `enabled_catalog_names`, and `enabled_catalog`. Do not judge success solely by the playbook exiting cleanly; verify both data types and which items were excluded.

## 7. Writing Readable and Maintainable Filter Chains

When a filter chain grows long, place each stage on its own line in the Jinja2 expression or capture named intermediate results.

Example selecting and then sorting names:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | sort(attribute='name')
   | map(attribute='name')
   | list }}
```

Here the pipeline is filter → sort records by `name` → extract names → build list. If you sort after `map`, you are sorting name strings; that might give the same output here, yet changes the semantics.

Quick-reference pattern table:

| Goal | Appropriate Filter Chain |
| --- | --- |
| Get all names from a list | `list_of_records \| map(attribute='name') \| list` |
| Select enabled records | `list_of_records \| selectattr('enabled', 'equalto', true) \| list` |
| Get names of enabled records | `list_of_records \| selectattr(...) \| map(attribute='name') \| list` |
| Iterate a dictionary via `loop` | `config_dict \| dict2items` |
| Select keys where `value.enabled` is true | `config_dict \| dict2items \| selectattr('value.enabled', 'equalto', true) \| map(attribute='key') \| list` |
| Filter dictionary by `value.enabled` | `config_dict \| dict2items \| selectattr('value.enabled', 'equalto', true) \| list \| items2dict` |

**Do not treat dictionary iteration order as a business contract.** Modern tools generally preserve insertion order, yet inventories merged from multiple sources or API responses may yield varying orders. If output order affects configuration files, sort explicitly with `sort` or defined rules before rendering templates.

### Prefer Pure Data Expressions

In playbooks, these filters produce a new value for use; they are not commands that modify hosts. Hence, identical inputs and conditions consistently produce identical outputs, which helps testing. Avoid attaching side effects during string assembly or shelling out to manipulate YAML data when clean filters solve the task.

When chains become hard to read, you can:

1. Store an intermediate variable like `enabled_services` in `vars:` or `set_fact:` if genuinely reused multiple times.
2. Use `assert:` to enforce input and output contracts.
3. Move complex configuration formatting into an appropriate `.j2` template file rather than stuffing heavy transformations into module arguments.
4. Name variables to reflect their data type, e.g. `service_catalog` (dictionary), `enabled_service_names` (list).

## 8. Validating Inputs Before Applying Changes to Infrastructure

Transformations rely on **actual data types**. Dynamic inventories, API feeds, or `group_vars` files can drift in schema; validate inputs especially when the output determines which hosts or services are acted upon.

Example for a list of services:

```yaml
- name: Every record must declare name, port, and enabled
  ansible.builtin.assert:
    that:
      - item is mapping
      - item.name is defined
      - item.port is defined
      - item.enabled is defined
      - item.enabled is boolean
    fail_msg: "Invalid service structure: {{ item | to_nice_yaml }}"
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name | default('missing name') }}"
```

This task belongs inside a play defining `services`. After schema validation passes, you can safely filter with `selectattr('enabled', 'equalto', true)`.

For a dictionary, validate each value:

```yaml
- name: Every catalog service must have port and enabled
  ansible.builtin.assert:
    that:
      - item.value is mapping
      - item.value.port is defined
      - item.value.enabled is defined
      - item.value.enabled is boolean
    fail_msg: "Invalid catalog entry at {{ item.key }}"
  loop: "{{ service_catalog | dict2items }}"
  loop_control:
    label: "{{ item.key }}"
```

To prevent a playbook from configuring the wrong hosts, separate two checks: **host list from inventory** (via `ansible-inventory --graph` or `ansible-playbook --list-hosts`) and **data filtered by Jinja2** (via `debug`, `assert`). Output can be syntactically valid yet operationally wrong if tags, environments, or hostnames are misconfigured.

### Missing, Empty, and Boolean Data Cases

| Input Data | What Can Happen | How to Handle |
| --- | --- | --- |
| Element missing `name` | `map(attribute='name')` yields undefined and fails on use | Use `assert` or an intentional `default` value |
| Element missing `enabled` | Filter output may be unexpected or error on attribute lookup | Use `selectattr('enabled', 'defined')` or validate schema |
| `enabled: "false"` (string) | Truthiness check treats it as enabled | Use YAML boolean `false` and type validation |
| `service_catalog` is a list | `dict2items` requires a dictionary and errors | Check with `is mapping` or omit `dict2items` |
| Need a mapping after filtering | `dict2items \| selectattr(...)` stays an item list | End with `items2dict` |
| Missing `key`/`value` in `items2dict` | May raise `KeyError` | Ensure items have matching field names or pass `key_name`/`value_name` |

**Sensitive data:** never use `debug` to print dictionaries containing tokens, passwords, or private keys. Use Ansible Vault/secret managers per policy and `no_log: true` on tasks handling secrets where appropriate. `no_log` does not encrypt underlying data and does not replace access control.

## 9. Applying in Configuration Management Templates and Playbooks

Suppose an application needs configuration for enabled services. In an illustrative Jinja2 template `templates/services.conf.j2`, you can write:

```jinja2
# Generated by Ansible
{% for svc in services | selectattr('enabled', 'equalto', true) | sort(attribute='name') %}
service {{ svc.name }} port={{ svc.port }}
{% endfor %}
```

With the initial sample data, the expected output has two service lines for `api` and `frontend`. This format is illustrative; real configurations must follow the syntax of the managed application.

Deploying to a Linux host via `ansible.builtin.template`:

```yaml
- name: Update service config after validating data
  ansible.builtin.template:
    src: templates/services.conf.j2
    dest: /etc/example/services.conf
    owner: root
    group: root
    mode: "0644"
  become: true
```

This snippet is only for a playbook with configured inventory, access permissions, and the matching template file. Before running on real systems, verify host scope, config syntax, `become` permissions, and review `--check --diff` when supported by the module. Check/diff mode helps preview expected changes, yet does not guarantee all modules or external side effects simulate completely.

You can also filter hosts by labels from dynamic inventory and use those names or attributes in templates. However, **filtering data inside a template does not replace host patterns or `--limit`**: Ansible selects hosts from inventory first, while template filters only control what content is generated for each selected host. These are two separate scope-control mechanisms.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `'str object' has no attribute 'enabled'` or attribute error | `map(attribute='name')` turned items into strings before `selectattr('enabled')` | Filter records first, extract names afterward |
| `dict2items requires a dictionary` | Passed a list or string into `dict2items` | Inspect input data and pass the right type |
| `'dict object' has no attribute 'port'` | A record lacks key `port` or nested depth is wrong | Print non-sensitive test structure; use `assert` or `default` |
| Filtering `enabled` gives wrong items | Boolean stored as string or predicate only checked truthiness | Check YAML schema and use `equalto, true` |
| `items2dict` raises `KeyError: key` | List elements lack default `key`/`value` fields | Pass matching `key_name` and `value_name` or fix schema |
| Output looks like a generator instead of a list | Missing `\| list` after `map`/`selectattr` when materializing | Add `\| list` before storing, counting, or displaying |
| Filtered dictionary remains a list of items | Forgot to convert back with `items2dict` | Add `\| items2dict` after filtering |
| Two inventory runs yield different ordering | Unstable order from API/variable source | Use `sort` before generating order-sensitive output |
| Data is right but playbook runs on wrong hosts | Host pattern, group, or `--limit` differs from filtered dataset | Run `--list-hosts` and cross-check inventory before applying changes |

When troubleshooting, inspect in sequence: **input type → one sample record → first filter → intermediate output → next filter → output type**. Splitting a filter chain into small `debug` tasks on localhost usually pinpoints the faulty step faster than reading a long Jinja2 traceback.

## 11. Self-Check Exercises

Use `filters-lab.yml` from Section 6 and solve the following tasks:

1. Produce a list of all service names in uppercase. Expected result: `['API', 'WORKER', 'FRONTEND']`.
2. Produce a list of ports for services with `enabled: true`. Expected result: `[8080, 8081]`.
3. From `service_catalog`, get the list of **disabled** service names. Expected result: `['old_worker']`.
4. Convert `service_catalog` using `dict2items(key_name='service', value_name='config')` and write a filter chain filtering by `config.enabled`.
5. Build dictionary `enabled_catalog` from the original catalog using `dict2items → selectattr → items2dict`; explain why `old_worker` is gone.
6. Add a record to `services` missing `enabled`; compare handling it via `selectattr('enabled', 'defined')` versus an `assert` task.
7. Create a template listing names and ports of enabled services sorted by name. Explain how to verify the output before using `template` to write the file on a server.

**Completion criteria:** you can identify the input type of each filter, use `map` to extract fields, use `selectattr` to select records, convert dictionaries with `dict2items` and back with `items2dict`, write readable filter chains, and validate data with `assert` before configuration-changing tasks.

## References

- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): data transformations in playbooks and templates.
- [Ansible — ansible.builtin.map](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/map_filter.html): applying filters or extracting attributes per element.
- [Ansible — ansible.builtin.selectattr](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/selectattr_filter.html): filtering sequences by attribute predicates.
- [Ansible — ansible.builtin.dict2items](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): converting dictionaries into lists of keys and values.
- [Ansible — ansible.builtin.items2dict](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/items2dict_filter.html): building dictionaries from key/value lists.
- [Jinja — Template Designer Documentation](https://jinja.palletsprojects.com/en/stable/templates/): syntax and behavior of `map`, `selectattr`, `sort`, `join`, and `list`.
