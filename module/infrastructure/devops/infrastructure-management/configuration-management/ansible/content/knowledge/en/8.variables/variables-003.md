# Accessing Nested Variables by Dot or Key Notation in Ansible

In Ansible, a variable is not always a single scalar value like `app_port: 8080`. When configuring multi-machine infrastructure, you frequently need to store **nested data structures**: an application with multiple ports, a host with multiple addresses, a service with endpoints, or a module result with multiple fields. These variables are declared in YAML—sourced from inventory, playbooks, roles, facts, `register` results, or dynamic data sources—and accessed via **Jinja2** expressions.

The two most common syntaxes are **dot notation** and **bracket/key notation**:

```jinja2
{{ app_config.web.port }}
{{ app_config['web']['port'] }}
```

Given the right structure, both expressions return the same value. However, **they are not completely equivalent in all cases**. The difference becomes critical when a key contains hyphens, dots, or special characters, is determined dynamically, or collides with method names such as `items`, `keys`, and `get`.

This lesson belongs to the **Variables** chapter in the Ansible infrastructure configuration automation track. You will learn how to read, write, and validate these expressions in playbooks, Jinja2 templates, inventories, facts, and host-specific variables, while avoiding missing-key errors and misaccessed data across multi-host operations.

## 1. Nested Data Structures: Dictionaries and Lists

Let's start with the following YAML variable, which can be placed in a playbook or a `group_vars/webservers.yml` file:

```yaml
app_config:
  name: catalog-api
  web:
    host: 127.0.0.1
    port: 8080
    tls:
      enabled: false
      certificate_path: /etc/catalog/tls.crt
  releases:
    - version: "1.4.0"
      artifact: catalog-1.4.0.tar.gz
    - version: "1.5.0"
      artifact: catalog-1.5.0.tar.gz
  metadata:
    owner: platform
    "owner-team": sre
    "app.name": catalog
    items: 2
```

This structure has two main building blocks:

- **Dictionary** (*mapping, map, hash*): a collection of keys and values, such as `app_config`, `web`, `tls`, and `metadata`. You access a value by key name.
- **List** (*sequence*): an ordered collection of elements, such as `releases`. You access elements by position, starting at index **0**.

Visualizing the path to the application port:

```text
app_config
  └── web
      ├── host = "127.0.0.1"
      ├── port = 8080
      └── tls
          ├── enabled = false
          └── certificate_path = "/etc/catalog/tls.crt"
```

The expression `app_config.web.port` means: retrieve the `app_config` variable, retrieve key `web` from that structure, and then retrieve key `port`. The expression `app_config['web']['port']` performs the same key-by-key lookup chain.

**YAML note:** `8080` is normally parsed as an integer and `false` as a boolean, whereas `"8080"` and `"false"` are strings. Access syntax does not automatically fix data types; when needed, use appropriate filters such as `| int` or `| bool`.

## 2. Dot Notation and Bracket Notation: Two Ways to Read Data

For simple keys such as `name`, `web`, or `port`, either style works.

| Purpose | Dot Notation | Bracket Notation |
| --- | --- | --- |
| Application name | `app_config.name` | `app_config['name']` |
| HTTP port | `app_config.web.port` | `app_config['web']['port']` |
| TLS status | `app_config.web.tls.enabled` | `app_config['web']['tls']['enabled']` |
| Certificate path | `app_config.web.tls.certificate_path` | `app_config['web']['tls']['certificate_path']` |

Inside a `debug` task:

```yaml
- name: Print connection information
  ansible.builtin.debug:
    msg:
      - "App: {{ app_config.name }}"
      - "Port (dot): {{ app_config.web.port }}"
      - "Port (key): {{ app_config['web']['port'] }}"
```

Assuming `app_config` contains the exact data declared above, both port lines print `8080`.

You can **mix the two styles** in long expressions:

```jinja2
{{ app_config.web['tls'].certificate_path }}
{{ app_config['web'].tls['enabled'] }}
```

This is valid, though within a module or role you should follow a consistent convention for easier code review. A simple rule of thumb is to **prefer bracket notation whenever the value is known to be a dictionary**, and reserve dot notation for simple keys with no risk of attribute collision.

### Key Difference: Lookup Order

In Jinja2, the two syntaxes have **different lookup orders**:

| Expression | Checked First | If Not Found, Checked Next |
| --- | --- | --- |
| `obj.name` | Attribute `name` on the object | Item with key `'name'` |
| `obj['name']` | Item with key `'name'` | Attribute `name` on the object |

Thus, `foo.bar` and `foo['bar']` usually behave identically when `foo` is an ordinary dictionary whose key does not collide with a method. However, when the same name exists as both an **object attribute** and a **data key**, the result can differ.

In particular, bracket notation **prioritizes keys**, though it does not always fail immediately if a key is missing—Jinja2 may still fall back to checking attributes. If you need to confirm that a key truly exists, use a membership check such as `'port' in app_config['web']` or the dictionary `get` method where appropriate.

## 3. Pitfall: Keys That Collide with Dictionary Methods

Python dictionaries provide methods such as `items()`, `keys()`, `values()`, `get()`, and `update()`. If a data dictionary has a key named `items`, dot notation may return the **method** of the dictionary rather than your declared value.

Example:

```yaml
service_meta:
  name: billing
  items: 12
  keys: 3
  update: weekly
```

Accessing the actual business values:

```jinja2
{{ service_meta['items'] }}   {# 12 #}
{{ service_meta['keys'] }}    {# 3 #}
{{ service_meta['update'] }}  {# weekly #}
```

Avoid:

```jinja2
{{ service_meta.items }}
{{ service_meta.keys }}
{{ service_meta.update }}
```

In those expressions, Jinja2 can resolve the same-named dictionary method before looking up the data key; the output may be a method representation or fail when processed further. This is a subtle bug because the YAML remains valid and Ansible does not report a missing variable.

**Safety rule:** always use bracket notation for keys like `items`, `keys`, `values`, `get`, `update`, `copy`, `clear`, or keys starting and ending with double underscores (`__...__`). Apply the same rule to any key that may collide with other attributes or methods.

If you genuinely want to call a dictionary method, express the intent explicitly:

```jinja2
{{ service_meta.get('items', 0) }}
```

Here, `.get(...)` is a **method call** used to read a key and supply a default if the key is absent. It is not equivalent to reading a key named `get`. You can also use `service_meta['items']` when you are certain the key exists.

## 4. Special Keys That Require Bracket Notation

Dot notation is convenient only for keys shaped like simple attribute names. In practice, keys coming from JSON, APIs, cloud tags, or external tool configs often contain dots, colons, hyphens, spaces, or begin with digits.

Example:

```yaml
resource:
  labels:
    "app.kubernetes.io/name": catalog
    "owner-team": platform
    "service:tier": backend
    "display name": Catalog API
    "2.1": release
```

Correct access:

```jinja2
{{ resource['labels']['app.kubernetes.io/name'] }}
{{ resource['labels']['owner-team'] }}
{{ resource['labels']['service:tier'] }}
{{ resource['labels']['display name'] }}
{{ resource['labels']['2.1'] }}
```

Expressions like `resource.labels.owner-team` do not denote a key named `owner-team`; the hyphen can be parsed as subtraction or fail to parse as intended. Similarly, `resource.labels.app.kubernetes.io/name` cannot access the string key `app.kubernetes.io/name`: each dot makes Jinja2 attempt another nested lookup.

| Key Form | Example | Recommended Access |
| --- | --- | --- |
| Simple key | `port` | `cfg.port` or `cfg['port']` |
| Contains hyphen | `owner-team` | `cfg['owner-team']` |
| Contains dot | `app.name` | `cfg['app.name']` |
| Contains colon | `checksum:md5` | `cfg['checksum:md5']` |
| Contains space | `display name` | `cfg['display name']` |
| Collides with method name | `items` | `cfg['items']` |
| Numeric string or version | `2.1` | `cfg['2.1']` |
| Key chosen at runtime | Variable `selected_key` | `cfg[selected_key]` |

Quoting YAML keys clarifies that special characters belong to **a single string key**. Do not confuse a string key `'0'` in a mapping with an integer index `0` used to retrieve the first element of a list.

## 5. Lists Inside Dictionaries: Index First, Then Key

Returning to `app_config.releases`:

```yaml
releases:
  - version: "1.4.0"
    artifact: catalog-1.4.0.tar.gz
  - version: "1.5.0"
    artifact: catalog-1.5.0.tar.gz
```

`releases` is a list of two dictionaries. Because indices start at 0:

```jinja2
{{ app_config['releases'][0]['version'] }}    {# "1.4.0" #}
{{ app_config.releases[1].artifact }}         {# "catalog-1.5.0.tar.gz" #}
```

The first expression performs:

1. Retrieve key `releases` from `app_config`.
2. Retrieve the element at index `0` in the list.
3. Retrieve key `version` from the dictionary at that position.

Use `[0]` or `[1]` when you need a specific element. If you need to process **all** elements, use `loop`:

```yaml
- name: Display list of available releases
  ansible.builtin.debug:
    msg: "Version {{ item['version'] }} is in {{ item['artifact'] }}"
  loop: "{{ app_config['releases'] }}"
```

Each `item` in the loop is a dictionary, so you continue accessing `item['version']` and `item['artifact']`.

### Do Not Confuse List Indexing with Dictionary Lookup

- `releases[0]`: first element of a list.
- `mapping['0']`: value of the string key `'0'` in a dictionary.
- `mapping[0]`: value of the **integer key** `0` in a dictionary, if present.

Whether YAML defines key `"0"` or key `0` affects lookup results. For JSON/API data, verify the actual data types before writing expressions.

### Missing Index

Accessing `app_config['releases'][5]` when the list has only two items fails to find data. In a playbook, an undefined-element error can fail the task. If the element is optional, check the list length first:

```yaml
- name: Print second release if present
  ansible.builtin.debug:
    msg: "{{ app_config['releases'][1]['version'] }}"
  when: app_config['releases'] | length > 1
```

Selecting by position only makes sense when list ordering has a defined meaning. For host lists or API results, order can vary; when selecting by property, filter on explicit values rather than assuming the first element is always right.

## 6. Dynamic Keys: Brackets Can Evaluate a Variable

When the key name is not fixed, brackets allow an **expression** as the key:

```yaml
service_ports:
  web: 8080
  metrics: 9090
  admin: 8081

selected_service: metrics
```

Expression:

```jinja2
{{ service_ports[selected_service] }}
```

The result is `9090`, because `selected_service` holds `metrics`. By contrast:

```jinja2
{{ service_ports['selected_service'] }}
```

looks up the **literal** key named `selected_service`, and will be missing if the dictionary has no such key.

| Expression | Key Looked Up |
| --- | --- |
| `service_ports['web']` | Literal string `web` |
| `service_ports[selected_service]` | Value stored in variable `selected_service` |
| `service_ports.web` | Field/key `web` via dot notation |
| `service_ports.selected_service` | Fixed field/key named `selected_service`; **not** substituted with the variable's value |

Example usage in a playbook:

```yaml
- name: Select port by service type
  ansible.builtin.debug:
    msg: "Port for {{ selected_service }} is {{ service_ports[selected_service] }}"
  when: selected_service in service_ports
```

The condition `selected_service in service_ports` ensures the selected key exists in the mapping. This lookup pattern is useful when a role applies the same logic to multiple services, or when inventory supplies `selected_service` per environment.

**Warning:** do not arbitrarily concatenate Ansible variable names as strings just to look up configuration. Instead of generating separate variables `web_port`, `metrics_port`, and `admin_port` and trying to look up dynamically constructed variable names, group them into a `service_ports` dictionary and select the key via `service_ports[selected_service]`.

## 7. Using Nested Variables Across Different Ansible Contexts

Jinja2 access syntax is consistent for reading data, but **how you embed the expression in YAML** depends on the field being used.

### 7.1. Text Fields or Module Parameters: Use `{{ ... }}`

```yaml
- name: Report current configuration
  ansible.builtin.debug:
    msg: "App {{ app_config['name'] }} listens on port {{ app_config['web']['port'] }}"

- name: Create working directory
  ansible.builtin.file:
    path: "{{ app_config['workdir'] }}"
    state: directory
    mode: '0755'
```

The second example assumes `app_config['workdir']` has been declared. Expressions inside `{{ ... }}` are evaluated by Jinja2 when Ansible processes the corresponding field.

### 7.2. `when` Conditionals: Use Raw Expressions, No `{{ ... }}`

```yaml
- name: Run when TLS is enabled
  ansible.builtin.debug:
    msg: "TLS is enabled for the application"
  when: app_config['web']['tls']['enabled'] | bool
```

`when` is an Ansible conditional keyword; its value is already a Jinja2 expression. Do not write `when: "{{ app_config.web.tls.enabled }}"`, as this adds an unnecessary templating layer and can trigger warnings or type handling issues.

Similarly, for `failed_when` or `changed_when`, write expressions directly. When a condition has multiple clauses, you can use a list in which conditions are combined with logical AND:

```yaml
when:
  - app_config is defined
  - app_config['web'] is defined
  - app_config['web']['port'] is defined
```

The first condition checks the root variable, and subsequent conditions are evaluated in that logical chain. In real systems, also check **data types** if inputs come from APIs or uncontrolled user variables.

### 7.3. Inside `.j2` Template Files

Here is a `templates/app.env.j2` file used to render application configuration:

```jinja2
APP_NAME={{ app_config['name'] }}
APP_PORT={{ app_config['web']['port'] }}
TLS_ENABLED={{ app_config['web']['tls']['enabled'] | ternary('true', 'false') }}
```

Task using the template:

```yaml
- name: Render application environment variables
  ansible.builtin.template:
    src: templates/app.env.j2
    dest: /etc/catalog/app.env
    owner: root
    group: root
    mode: '0644'
```

When variable contents change, the `template` module detects the difference and updates the file. This is how inventory/role data is pushed into configuration files as **desired state**.

Note that the example file above contains only non-sensitive data. For secrets, manage file permissions, access control, and logs appropriately; `mode: '0644'` is not suitable for a file containing passwords.

### 7.4. Inside `loop` with an Item Variable

```yaml
- name: Print artifact for each release
  ansible.builtin.debug:
    msg: "{{ release['version'] }} -> {{ release['artifact'] }}"
  loop: "{{ app_config['releases'] }}"
  loop_control:
    loop_var: release
```

Naming the loop variable `release` via `loop_control.loop_var` clarifies the current item, especially when a role has nested loops or included task files.

## 8. Runnable Playbook Example on Localhost

The following example needs no remote SSH host. Create `nested-vars-demo.yml` in any practice directory:

```yaml
---
- name: Practice accessing nested variables
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_config:
      name: catalog-api
      web:
        host: 127.0.0.1
        port: 8080
        tls:
          enabled: false
      releases:
        - version: "1.4.0"
          artifact: catalog-1.4.0.tar.gz
        - version: "1.5.0"
          artifact: catalog-1.5.0.tar.gz
      metadata:
        "owner-team": sre
        "app.name": catalog
        items: 2

    selected_metadata_key: owner-team

  tasks:
    - name: Compare dot and key notation
      ansible.builtin.debug:
        msg:
          - "Dot notation: {{ app_config.web.port }}"
          - "Key notation: {{ app_config['web']['port'] }}"
          - "First release: {{ app_config['releases'][0]['version'] }}"
          - "Special key: {{ app_config['metadata']['app.name'] }}"
          - "Dynamic key: {{ app_config['metadata'][selected_metadata_key] }}"
          - "Method-colliding key: {{ app_config['metadata']['items'] }}"

    - name: Validate port and releases
      ansible.builtin.assert:
        that:
          - app_config['web']['port'] | int == 8080
          - app_config['releases'] | length == 2
          - app_config['metadata']['items'] == 2

    - name: Loop over releases
      ansible.builtin.debug:
        msg: "Artifact {{ release['version'] }}: {{ release['artifact'] }}"
      loop: "{{ app_config['releases'] }}"
      loop_control:
        loop_var: release
```

Run from a terminal with Ansible installed:

```bash
ansible-playbook -i localhost, -c local nested-vars-demo.yml
```

`localhost,` is an inline inventory containing one host; the trailing comma tells Ansible the argument is an inline host list. The playbook explicitly sets `connection: local`, so no SSH to another machine is needed.

You should expect to see `8080` for both access syntaxes, `1.4.0` for the first element, `catalog` for key `app.name`, `sre` for dynamic key `owner-team`, and `2` for key `items`. The `debug` and `assert` tasks in this example do not modify system configuration; exact formatting depends on your Ansible installation and environment.

### Controlled Error Experiment

After a successful run, replace one expression in the `debug` task with:

```jinja2
{{ app_config.metadata.items }}
```

Compare the output with:

```jinja2
{{ app_config['metadata']['items'] }}
```

The dot-notation expression may evaluate to the `items` method instead of the integer `2`. Restore bracket notation after observing. Do not generalize from this comparison that every object behaves identically to a Python dictionary; always verify what object is being accessed first.

## 9. Accessing Variables in `hostvars`, `groups`, and Facts

When operating multiple hosts via static or dynamic inventory, you often need to read variables of the current host or another host.

### 9.1. `hostvars` Is a Mapping Keyed by Hostname

Suppose your inventory has host `web01` with variable `app_config`:

```jinja2
{{ hostvars['web01']['app_config']['web']['port'] }}
```

`hostvars` is a mapping from **inventory hostnames** to each host's variables. `hostvars['web01']` looks up the host by its exact inventory name. If a variable `target_host` holds `web01`, you can write:

```jinja2
{{ hostvars[target_host]['app_config']['web']['port'] }}
```

For the current host:

```jinja2
{{ hostvars[inventory_hostname]['app_config']['web']['port'] }}
```

Here, `inventory_hostname` is a special variable provided by Ansible representing the current host's name in the inventory; it is not necessarily the same as its IP address or OS hostname.

To get the first hostname in a group:

```jinja2
{{ groups['webservers'][0] }}
```

This works only if group `webservers` exists and has at least one host. To use that hostname to retrieve a variable:

```jinja2
{{ hostvars[groups['webservers'][0]]['app_config']['web']['port'] }}
```

Do not blindly pick element `[0]` for sensitive operations when group order carries no business meaning. In multi-host infrastructure, identify target hosts using explicit criteria.

### 9.2. Facts Are Collected Nested Data

When a playbook enables `gather_facts: true` or calls `ansible.builtin.setup`, facts are commonly accessed through the `ansible_facts` mapping:

```jinja2
{{ ansible_facts['os_family'] }}
{{ ansible_facts['distribution'] }}
```

Example using facts in a conditional:

```yaml
- name: Run only on Debian family
  ansible.builtin.debug:
    msg: "Host belongs to Debian family"
  when: ansible_facts['os_family'] == 'Debian'
```

This task assumes facts have been gathered; if `gather_facts: false` and no valid fact source exists, the expression may be undefined. Detailed interface/network facts are also nested, with key names depending on OS, connection type, and returned data. Inspect actual facts before writing deep access paths.

### 9.3. `register` Results Can Contain Dictionaries and Lists

A task captures a module's result with `register`:

```yaml
- name: Read system uptime
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false

- name: Print stdout and return code
  ansible.builtin.debug:
    msg:
      - "stdout: {{ uptime_result['stdout'] }}"
      - "rc: {{ uptime_result['rc'] }}"
```

`changed_when: false` is appropriate here because `uptime` only reads state. On commands with side effects, setting `changed_when: false` arbitrarily only **hides change reporting**—it does not make the command idempotent.

When a task has both `loop` and `register`, the result normally contains a `results` list where each item is the result dictionary for one iteration. You can use `registered_result['results'][0]['stdout']` after verifying the list is non-empty and each element contains `stdout`. Failed tasks, skipped tasks, or different modules may return different keys; do not assume every element shares the same fields.

## 10. When a Key or Branch Does Not Exist

Reading a path that does not exist in the data can produce an **undefined** value. In Ansible, using an undefined variable usually causes a template or task error. That can be desirable: configuration bugs should be caught rather than silently using wrong values.

For example, if `app_config.web.tls` exists but lacks `certificate_path`, this expression can error:

```jinja2
{{ app_config['web']['tls']['certificate_path'] }}
```

You can classify data into three categories:

- **Required**: missing data is an error; validate and fail fast with `assert`.
- **Optional**: missing data can use a fallback via `default` or `get` when the input structure allows.
- **Wrong data type**: raise an error or normalize beforehand rather than blindly coercing any type into an assumed value.

### 10.1. Using the `default` Filter for Optional Keys

If `app_config['web']` is guaranteed to exist and be a dictionary:

```jinja2
{{ app_config['web']['port'] | default(8080) }}
```

If key `port` is missing, `default` returns `8080`. By default, `default` handles **undefined**; it does not treat `0`, `false`, or an empty string as missing unless you pass `true` as the second argument:

```jinja2
{{ value | default('fallback') }}
{{ value | default('fallback', true) }}
```

The second expression also replaces *falsy* values like `false` or `0`, so **do not apply it mechanically** to booleans or numbers where `false`/`0` is meaningful.

**Limitation:** `default` on the leaf key does not automatically turn a malformed parent structure into a valid dictionary. If `app_config['web']` is `null`, a string, or non-schema data, accessing `['port']` can still fail. For branches that might not exist, validate the parent first.

### 10.2. Checking `is defined` Layer by Layer

If you need to read a value when the `web` branch might be missing:

```yaml
- name: Display port only when data is complete
  ansible.builtin.debug:
    msg: "Port: {{ app_config['web']['port'] }}"
  when:
    - app_config is defined
    - app_config['web'] is defined
    - app_config['web']['port'] is defined
```

The three conditions are combined with logical AND, preventing deep access when a parent is undefined. When inputs come from users or APIs, add checks verifying the parent is a mapping if necessary.

If the port is **required** data, an `assert` task gives clearer errors than letting a template fail deep inside a task:

```yaml
- name: Validate required application configuration
  ansible.builtin.assert:
    that:
      - app_config is defined
      - app_config['web'] is defined
      - app_config['web']['port'] is defined
    fail_msg: "Missing app_config.web.port in input variables"
```

### 10.3. Using `get` to Provide Defaults in Dictionaries

When you **know for certain** that `app_config` and `app_config['web']` are dictionaries:

```jinja2
{{ app_config['web'].get('port', 8080) }}
```

Or, for optional data where every existing branch is guaranteed to be a dictionary:

```jinja2
{{ (app_config | default({})).get('web', {}).get('port', 8080) }}
```

The second expression works when `app_config` or `web` is **absent**, but does not protect against `web: null` or `web: "string"`. Separating schema errors from missing optional data is important to prevent generating misconfigured systems silently.

**A Jinja2 detail:** `data['get']` looks up a key named `get` if that key exists; `data.get('port')` calls the dictionary method. These two expressions serve different purposes.

## 11. Debugging Nested Expressions

When a template or playbook fails with undefined, type mismatch, or unexpected results, inspect systematically:

1. **Check the variable source**: is the variable declared in inventory, `group_vars`, `host_vars`, play vars, role vars, or extra vars? Does the source match the target environment?
2. **Check the data type**: is the value a dictionary, list, string, number, or `null`? A value that looks like `8080` may be a string when read from INI.
3. **Walk layer by layer**: check `app_config`, then `app_config['web']`, then `app_config['web']['port']`, rather than writing a deep path all at once.
4. **Look for name collisions**: `items`, `keys`, `values`, `get`, and keys with dots or hyphens must be accessed using brackets.
5. **Check the right host**: variables on `web01` may differ from `web02` due to `host_vars` or dynamic inventory.
6. **Verify at runtime**: use `debug`/`assert` in a test environment and re-run after fixing.

Example inspecting a branch's type:

```yaml
- name: Check data type of web branch
  ansible.builtin.debug:
    msg: "{{ app_config['web'] | type_debug }}"
```

In practice, `type_debug` might output `dict`, confirming the expected path is a dictionary. If the source is an API or a JSON/YAML file maintained by multiple teams, explicitly validate types and schema.

To inspect a non-sensitive variable structurally:

```yaml
- name: Inspect web configuration for diagnostics
  ansible.builtin.debug:
    var: app_config['web']
```

For data containing passwords, tokens, or private keys, **never print the entire dictionary to logs**. Use Ansible Vault or a secret manager to protect stored data; when handling secrets, set `no_log: true` on appropriate tasks, restrict log viewing permissions, and display only non-sensitive fields during investigation.

### Common Error Scenarios Table

| Symptom | Typical Cause | Fix |
| --- | --- | --- |
| `data.items` does not return expected count | Key `items` collides with dictionary method | Use `data['items']` |
| `labels.owner-team` fails or gives strange output | Key name contains a hyphen | Use `labels['owner-team']` |
| `labels.app.name` does not return tag value | Actual key is the string `app.name` | Use `labels['app.name']` |
| `dict.selected_key` fails to fetch dynamic key | Dot notation treats `selected_key` as a literal name | Use `dict[selected_key]` |
| `services[0]` returns no config | `services` is a dictionary or an empty list | Check `type_debug` and `length` |
| Deep field reports undefined | Missing root variable, parent branch, or child key | Use `is defined`, `assert`, or `default` per schema |
| `when` behaves unexpectedly | Expression wrapped in `{{ }}` or uses string `"false"` | Write raw expression and use proper type/filters |
| Accessing `ansible_facts` fails | Facts were not gathered or key is absent | Check `gather_facts` and returned data |
| `hostvars['web01']` missing variable | Host not in inventory, different scope, or source not loaded | Check `ansible-inventory --host web01` |
| `debug` output leaks sensitive data | Entire structure with secrets was printed | Print only needed fields, protect logs, use `no_log` |

## 12. Hands-on Exercises and Self-Check Questions

### Hands-on Exercises

Create `nested-vars-demo.yml` from Section 8, run it successfully, and extend it:

1. Add `app_config['web']['tls']['certificate_path']`; print the path using both dot notation and bracket notation.
2. Add key `"build.version": "2026.12"` into `app_config['metadata']`; read the value using bracket notation.
3. Add keys `keys: 4` and `values: 8` into metadata; compare `app_config.metadata.keys` with `app_config['metadata']['keys']`.
4. Change `selected_metadata_key` from `owner-team` to `app.name`; keep the expression `app_config['metadata'][selected_metadata_key]` unchanged and observe the result.
5. Add a third element to `releases`; make the `loop` task print all three versions.
6. Temporarily remove the `port` key and use `default(8080)` or `assert` to observe the two different strategies for missing data.
7. Create an inventory with two lab hosts having different `app_config` values, then inspect `hostvars[inventory_hostname]['app_config']['web']['port']` in an appropriate playbook.

For exercises involving inventory or facts, use only test hosts you are authorized to manage. Never put real tokens or passwords into `debug` or commit them to a repository.

### Self-Check Questions

**1. Are `app_config.web.port` and `app_config['web']['port']` always identical?**  
No. For dictionaries with ordinary keys, the result is usually the same. When a key collides with an attribute/method name or contains special characters, dot notation can yield a different result; bracket notation prioritizes keys.

**2. Which syntax correctly reads the key `owner-team`?**  
`metadata['owner-team']`. Hyphens cannot be used in standard attribute-style access.

**3. How does `metadata[selected_key]` differ from `metadata['selected_key']`?**  
The first uses the **value of variable** `selected_key` as the key; the second looks up the literal string `selected_key`.

**4. Why does `releases[0]['version']` require `[0]`?**  
Because `releases` is a list; `0` is the index of the first element. Inside that element is a dictionary containing key `version`.

**5. When should you use `default` versus `assert`?**  
`default` is suited for optional values that have a valid fallback. `assert` is suited when missing data is a configuration error that should fail early.

**6. Should you write `{{ app_config.web.tls.enabled }}` inside `when`?**  
No. Use a raw expression directly, such as `when: app_config['web']['tls']['enabled'] | bool`.

**7. Which expression retrieves the `port` variable of host `web01` from inventory?**  
`hostvars['web01']['app_config']['web']['port']`, assuming host `web01` and those variable branches actually exist.

When configuring infrastructure with Ansible, treat nested variables as a **data contract**: know clearly which parts are dictionaries, which are lists, which keys are required, which are optional, and what types are expected. Dot notation keeps expressions short for simple keys; **bracket notation is the clearer and safer choice for key access**, especially with inventory data, APIs, cloud metadata, and multi-layered configurations. Using the right syntax makes playbooks, roles, and Jinja2 templates easier to validate, re-run, and maintain consistently across hosts.

## References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Frequently Asked Questions: dot notation and array notation](https://docs.ansible.com/projects/ansible/latest/reference_appendices/faq.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Jinja — Variables and expressions](https://jinja.palletsprojects.com/en/stable/templates/#variables)
