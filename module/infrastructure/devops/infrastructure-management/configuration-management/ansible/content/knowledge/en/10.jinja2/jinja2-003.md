# Using Filters for Type Conversion and Data Formatting

## 1. Learning Objectives

In Ansible, values coming from inventory, environment variables, command output, APIs, or JSON/YAML files do not always have the **data type** a module expects. For example, an application port may be entered as the string `"8080"` but need numeric comparison; a `"false"` flag from config cannot be tested like a non-empty string; a host list like `"web01,web02"` cannot be iterated directly as a list. **Jinja2 filters** help convert, normalize, and format these values.

Within the **Jinja2** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, this lesson helps you use filters alongside inventory, connections, playbooks, modules, Jinja2 variables, roles, and collections to automate configuration consistently across many hosts. Examples use illustrative data and do not require Ansible Vault or real target hosts.

After this lesson, you will be able to:

1. Read `{{ value | filter(args) | another_filter }}` syntax and trace how data passes through transformation steps.
2. Use `int`, `float`, `bool`, `string`, and `type_debug` to handle data types with validation.
3. Convert between strings and lists, and between dictionaries and lists of key–value pairs.
4. Convert data between Ansible structures and JSON/YAML strings, and format strings, byte sizes, or timestamps.
5. Handle undefined variables, malformed data, and avoid passing secrets or unverified values into templates.
6. Apply filters in a runnable `localhost` playbook and verify results with `assert` and `debug`.

## 2. What Is a Filter and Where Does It Execute?

A **filter** takes an input value and returns a transformed value. Jinja2 expressions use the pipe symbol `|`:

```jinja2
{{ raw_port | int }}
{{ service_name | trim | lower | replace(' ', '-') }}
{{ host_csv | split(',') | map('trim') | list }}
```

In the third expression, data is processed **from left to right**:

```text
"web01, web02 "
     |
     | split(',')
     v
["web01", " web02 "]
     |
     | map('trim')
     v
iterator of whitespace-trimmed strings
     |
     | list
     v
["web01", "web02"]
```

Filters in Ansible templates are evaluated on the **control node**, where Ansible runs. Filters **do not connect** to managed nodes on their own; reading remote data, installing packages, or writing files remains the job of modules and connection plugins. A filter can process a gathered fact or an inventory variable, but it does not gather that fact itself.

### Three Frequently Confused Concepts

| Concept | Example | Purpose |
| --- | --- | --- |
| **Filter** | `port_text \| int` | Transforms a value and returns a result |
| **Test** | `port_value is number` | Checks a condition and returns true/false |
| **Module** | `ansible.builtin.copy` | Performs task work, potentially modifying target hosts |

In `when` or `assert.that`, write **plain Jinja2 expressions** without wrapping them in `{{ ... }}`:

```yaml
- name: Run only when port number is valid
  ansible.builtin.debug:
    msg: "Verified port: {{ raw_port | int }}"
  when: (raw_port | int) >= 1024
```

This snippet only illustrates syntax. In real systems, if `raw_port` might contain letters or invalid values, **validate the source before casting**; `int` may return a default value when parsing fails, producing wrong results without failing as expected.

## 3. Checking Types Before and After Conversion

YAML supports strings, numbers, booleans, lists, and mappings. However, data read from environment variables, CLI flags, APIs, or `stdout` often arrives as strings. Before converting, know what type you currently have.

```yaml
---
- name: Observe data types via Jinja2
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    port_as_text: "8080"
    port_as_number: 8080
    enabled_as_text: "false"
    enabled_as_bool: false

  tasks:
    - name: Print observed data types
      ansible.builtin.debug:
        msg:
          - "port_as_text={{ port_as_text | type_debug }}"
          - "port_as_number={{ port_as_number | type_debug }}"
          - "enabled_as_text={{ enabled_as_text | type_debug }}"
          - "enabled_as_bool={{ enabled_as_bool | type_debug }}"
```

`type_debug` (full name `ansible.builtin.type_debug`) shows the Python/Ansible type name received by the template, such as `str`, `int`, `bool`. In some versions or data sources, strings may carry internal wrapper types; inspect the actual output.

For critical logic, **prefer type tests** rather than comparing the string printed by `type_debug`:

```yaml
- name: Confirm types before using
  ansible.builtin.assert:
    that:
      - port_as_number is number
      - port_as_text is string
      - enabled_as_bool is boolean
```

Tests such as `is string`, `is number`, `is mapping`, and `is sequence` belong to Jinja2 and return booleans. `is sequence` also evaluates true for strings, so when confirming a **list of hosts**, additionally check `is not string` or enforce explicit data constraints.

> **Distinction to keep in mind:** quotes in YAML typically indicate a string value `"8080"`, whereas unquoted `8080` is a number. However, when a Jinja2 expression is rendered in a playbook, Ansible can preserve native data types depending on the current version's templating behavior. Do not infer type solely from how a value looks when `debug` prints it; use type tests or `type_debug`.

## 4. Converting to Numbers: `int` and `float`

The two most common filters for converting numeric strings into values suitable for math or comparisons are:

| Expression | Expected Result | Purpose |
| --- | --- | --- |
| `"8080" \| int` | Integer `8080` | Port comparisons, counts |
| `"0.75" \| float` | Float `0.75` | Ratios or thresholds |
| `"12" \| int + 3` | Integer `15` | Math after conversion |
| `"3.9" \| float` | Float `3.9` | Preserves decimal fraction |
| `"3.9" \| int` | Not a proper rounding method | Do not convert float to int when fractional precision matters |

For expressions with arithmetic operators, **use parentheses** to make the scope of the cast explicit:

```jinja2
{{ (workers_text | int) + 2 }}
{{ (ratio_text | float) * 100 }}
```

### 4.1. Input Data Must Be Validated

With Jinja2 `int`/`float`, when conversion fails, the filter may return a **default value** (typically `0` or `0.0`). A result of `0` can look plausible while masking input errors such as `"eight"`.

For positive decimal integer inputs such as application ports, validate the string pattern before converting:

```yaml
- name: Validate port string
  ansible.builtin.assert:
    that:
      - raw_port is string
      - raw_port is match('^[0-9]+$')
      - (raw_port | int) >= 1024
      - (raw_port | int) <= 65535
    fail_msg: "raw_port must be a decimal integer string in range 1024-65535"

- name: Use validated port integer
  ansible.builtin.debug:
    msg: "Integer port: {{ raw_port | int }}"
```

`match` is a regular-expression **test**. The port range and string format in this example are lab requirements; a real piece of software might allow another range. If an application needs financial or scientific precision, binary `float` can introduce rounding error; choose an exact representation and validate constraints accordingly.

### 4.2. Avoid Operator Precedence Mistakes

These two expressions differ:

```jinja2
{{ (raw_count | int) + 5 }}
{{ (raw_count + '5') | int }}
```

If `raw_count` is the string `"10"`, the first expression returns `15`, whereas the second concatenates `"105"` and converts it to `105`. Perform arithmetic directly on the cast value when numeric calculation is intended.

## 5. Converting to Boolean: `bool` and Common Pitfalls

Configuration data often contains `"true"`, `"false"`, `"yes"`, or `"off"` as **strings**. A non-empty string in a regular conditional expression can be treated as truthy, even when its text content is `"false"`.

```yaml
vars:
  restart_as_text: "false"

tasks:
  - name: Run only if value is actually true
    ansible.builtin.debug:
      msg: "Restart requested"
    when: restart_as_text | bool
```

In this example, `restart_as_text | bool` returns `false`, so the task is **skipped**. Do not write `when: restart_as_text` if the data source can provide the string `"false"`.

According to the `ansible.builtin.bool` documentation, recognized inputs are:

| Input Data | Result |
| --- | --- |
| `true`, `"true"`, `"yes"`, `"on"`, `1`, `"1"` | `true` |
| `false`, `"false"`, `"no"`, `"off"`, `0`, `"0"` | `false` |
| `"TRUE"`, `"FALSE"`, uppercase/lowercase variants | Parsed case-insensitively |
| `"enabled"`, `"disabled"`, `[]`, `null`, invalid structures | **Not in the standard value set; may emit a deprecation warning** |

**Do not use `bool` as an "is non-empty" check for arbitrary types.** For any string, use `value | length > 0` after ensuring it is defined and of the expected type. For lists, use `items | length > 0`. If you need general "truthy/falsy" logic, check the `is truthy` and `is falsy` **tests**, and evaluate input semantics explicitly.

For critical configuration settings, **validate against an accepted value set** before calling `bool`:

```yaml
- name: Accept only string true or false
  ansible.builtin.assert:
    that:
      - raw_enabled is string
      - (raw_enabled | lower) in ['true', 'false']
    fail_msg: "raw_enabled must be 'true' or 'false'"

- name: Use properly typed boolean
  ansible.builtin.debug:
    msg: "Feature enabled: {{ raw_enabled | bool }}"
```

This reduces the risk of mistyping `"flase"` and silently getting an unintended result. `| bool` is an Ansible filter; inside `when`, `{{ }}` is unnecessary.

## 6. Strings, Lists, and Transformations Across Multiple Elements

### 6.1. Converting Delimited Strings to Lists with `split`

Input:

```yaml
vars:
  host_csv: "web01, web02, web03"
```

Expression:

```jinja2
{{ host_csv | split(',') | map('trim') | list }}
```

Expected result: `["web01", "web02", "web03"]`. What each filter does:

- `split(',')` splits a string by comma, returning a list of strings.
- `map('trim')` applies `trim` to each element, removing leading/trailing whitespace.
- `list` materializes the `map` output into an actual list usable in `loop` or multiple accesses.

**Common pitfall:** `host_csv | list` is **not** how to convert a CSV string into a list of hosts; applying `list` to a string produces a list of **characters**. You must use `split` with the proper separator.

If the string has `",,"` or extra whitespace, add a filter to remove empty items:

```jinja2
{{ host_csv | split(',') | map('trim') | reject('equalto', '') | list }}
```

`reject` selects elements that **fail** the given test; the final output still needs `list` when you want to store a materialized list.

### 6.2. Converting a List Back to a String with `join`

```yaml
vars:
  web_hosts:
    - web01
    - web02
    - web03

tasks:
  - name: Print list of hosts
    ansible.builtin.debug:
      msg: "{{ web_hosts | join(', ') }}"
```

Result: `web01, web02, web03`.

`join` returns a string; it **does not preserve element boundaries** if an element itself contains the delimiter. When sending structured data to an API or writing machine-readable config files, JSON/YAML is usually safer than manual string joining.

### 6.3. Batch Type Conversion with `map`

```yaml
vars:
  ports_as_text:
    - "8001"
    - "8002"
    - "8003"

tasks:
  - name: Print ports as numbers
    ansible.builtin.debug:
      msg: "{{ ports_as_text | map('int') | list }}"
```

The result is a list of integers `[8001, 8002, 8003]`. Validate inputs beforehand if they might contain letters or invalid values, since `int` can turn invalid entries into `0`.

## 7. Converting Dictionaries to Lists and Back

This is useful when iterating over a mapping to generate configuration lines, or when an API/CMDB sends a list of `key`/`value` pairs.

### 7.1. `dict2items`: Dictionary → List

Source:

```yaml
vars:
  service_ports:
    web: 8080
    metrics: 9090
```

Expression:

```jinja2
{{ service_ports | dict2items }}
```

Result format:

```yaml
- key: web
  value: 8080
- key: metrics
  value: 9090
```

Example task:

```yaml
- name: Show each port by service
  ansible.builtin.debug:
    msg: "Service {{ item.key }} uses port {{ item.value }}"
  loop: "{{ service_ports | dict2items }}"
```

`dict2items` turns a mapping into a list for use with `loop`. It **does not read inventory files or scan the network**.

You can rename the two fields if readers or APIs use different names:

```jinja2
{{ service_ports | dict2items(key_name='service', value_name='port') }}
```

Each element is now a mapping with keys `service` and `port`.

### 7.2. `items2dict`: List → Dictionary

```yaml
vars:
  service_entries:
    - key: web
      value: 8080
    - key: metrics
      value: 9090
```

Expression:

```jinja2
{{ service_entries | items2dict }}
```

Returns the equivalent mapping:

```yaml
web: 8080
metrics: 9090
```

With custom field names:

```yaml
vars:
  app_entries:
    - service: web
      port: 8080
    - service: metrics
      port: 9090

tasks:
  - name: Convert back to dictionary
    ansible.builtin.debug:
      msg: "{{ app_entries | items2dict(key_name='service', value_name='port') }}"
```

Every item must have the exact keys specified by `key_name` and `value_name`; otherwise, the filter may raise `KeyError`. If multiple items share the same key, converting to a dictionary can **lose duplicate-key data**; detect duplicates before building deployment structures.

## 8. Converting Between Data Structures and JSON/YAML Strings

### 8.1. `to_json`, `to_yaml`, and Pretty Forms

Input is an Ansible mapping:

```yaml
vars:
  app_config:
    name: demo
    enabled: true
    ports:
      - 8080
      - 9090
```

Common expressions:

```jinja2
{{ app_config | to_json }}
{{ app_config | to_nice_json(indent=2) }}
{{ app_config | to_yaml }}
{{ app_config | to_nice_yaml(indent=2) }}
```

These filters produce **serialized strings**; `to_json`/`to_yaml` suit machine-readable interchange, while `to_nice_json`/`to_nice_yaml` format output for human readability. Placing the output in `ansible.builtin.copy.content` or a `.j2` file writes that JSON/YAML string to the file.

Important notes:

- `to_json` and `to_nice_json` may escape Unicode characters into `\u....` sequences by default. Use `ensure_ascii=False` when the format needs to preserve non-ASCII characters (such as Vietnamese) directly.
- `indent` controls indentation; `sort_keys` (where supported) controls key sorting.
- `to_yaml` and `to_nice_yaml` use PyYAML and may wrap long lines automatically. The `width` option adjusts line width, e.g. `to_nice_yaml(width=1337)`.
- Serializing to a string for display **does not change** the original variable. Do not assume data has become a dictionary just because printed text looks like YAML.

Example saving a JSON configuration with `copy` on the control node in a lab:

```yaml
- name: Save configuration as JSON
  ansible.builtin.copy:
    dest: /tmp/jinja-filters-config.json
    content: "{{ app_config | to_nice_json(indent=2, ensure_ascii=False) }}\n"
    mode: '0600'
```

`mode: '0600'` illustrates local file permissions on Unix systems. If the content contains real secrets, you must also manage storage location, access controls, and logs; **serialization is not encryption**.

### 8.2. `from_json` and `from_yaml`: String → Structure

Suppose you receive data as a **string**:

```yaml
vars:
  api_json: |
    {"name":"demo","port":8080,"enabled":true}
  settings_yaml: |
    name: demo
    port: 8080
    enabled: true
```

You can parse them:

```jinja2
{{ api_json | from_json }}
{{ settings_yaml | from_yaml }}
```

The result is a structure accessible as `data['port']`, `data['enabled']`. In Ansible, some contexts can **auto-parse** JSON/YAML strings into structures, so these filters are mainly needed when you genuinely have **string** data, such as `stdout` from a command or API.

Example when command output is stored in `register_result.stdout`:

```yaml
- name: Parse JSON string into dictionary
  ansible.builtin.set_fact:
    parsed_payload: "{{ register_result.stdout | from_json }}"
```

This is an **illustrative task snippet** assuming `register_result.stdout` already holds valid JSON. `from_json` errors if the input is not valid JSON; verify the source, schema, and error handling according to your workflow. For `from_yaml`, the input must also be a **string**. Passing an already-parsed list/dict into `from_yaml` is incorrect and triggers deprecation warnings in recent versions.

> **Data safety:** parsing YAML/JSON only interprets data; it does not enforce authorization or guarantee trustworthiness of the content. After parsing, verify required fields, types, and values before using them in commands, templates, URLs, or configuration files.

## 9. Text Normalization and Human-Readable Formatting

### 9.1. Common String Filters

| Input / Filter | Expected Result | Use Case |
| --- | --- | --- |
| `" Web API " \| trim` | `"Web API"` | Remove surrounding whitespace |
| `"Production" \| lower` | `"production"` | Normalize environment labels |
| `"web" \| upper` | `"WEB"` | Print headers and code identifiers |
| `"app server" \| replace(' ', '-')` | `"app-server"` | Create simple slugs |
| `"api01" \| capitalize` | `"Api01"` | Format display labels |
| `"web01,web02" \| split(',')` | `["web01", "web02"]` | Split string into a list |
| `['web01', 'web02'] \| join(',')` | `"web01,web02"` | Join elements into a string |

Example building a log filename from an application label:

```yaml
vars:
  application_name: " Inventory Service "
tasks:
  - name: Preview normalized name
    ansible.builtin.debug:
      msg: "{{ application_name | trim | lower | replace(' ', '-') }}.log"
```

Result: `inventory-service.log`. This is a simple example; in production, filenames derived from external input require validation rules against disallowed characters, `/`, `..`, and special symbols. `lower`/`replace` is **not** a path-safety sanitizer.

### 9.2. Formatting Storage Sizes

Some configurations return sizes in bytes, whereas operational reports need human-readable strings:

```jinja2
{{ 10240 | human_readable }}
{{ '10 KB' | human_to_bytes }}
```

Per Ansible documentation examples, `10240 | human_readable` produces output like `10.00 KB`; `human_to_bytes` converts valid size strings into byte counts. Pay close attention to units, rounding rules, and `isbits` when working with bits/bytes; do not assume `GB` in every tool uses the same base as `GiB`.

`human_readable` is useful for **display**; when comparing values against thresholds, use validated numeric byte counts.

### 9.3. Formatting Time with `strftime`

`strftime` accepts a format string and optionally an epoch timestamp (in seconds):

```jinja2
{{ '%Y-%m-%d' | strftime(seconds=1441357287, utc=true) }}
```

The output for this sample epoch is `2015-09-04` in UTC. If `utc=true` is omitted, the result may depend on the control node's timezone. For logs or audit artifacts, specify the timezone explicitly and do not treat `ansible_date_time` gathered at the start of a play as the current time if the playbook runs for a long time.

When the source is a date-time string rather than an epoch, `to_datetime` can parse it according to a specified format. Computing time differences requires accounting for timezones, precision, and input format; avoid slicing strings manually to derive timestamps.

## 10. Handling Undefined Variables and Default Values

Another filter frequently combined with type casting is `default`:

```jinja2
{{ app_port | default('8080') | int }}
{{ service_name | default('web') | trim | lower }}
```

When `app_port` is **undefined**, the first expression uses the string `"8080"` and converts it to an integer. However:

- `default('8080')` by default replaces only when the variable is **undefined**, not `0`, `false`, or empty strings.
- `default('8080', true)` also replaces **falsy** values. Use this option deliberately because `0` or `false` can be valid configuration values.
- If a user **already supplied an invalid value** such as `"not-a-port"`, `default` does not fix it and `int` may return `0`. An `assert` step is still required.

Example in a playbook:

```yaml
- name: Require application identifier
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name is string
      - (app_name | trim | length) > 0

- name: Normalize application name
  ansible.builtin.debug:
    msg: "{{ app_name | trim | lower }}"
```

In Ansible modules using variables from `group_vars`, `host_vars`, roles, and Vault, a missing variable is sometimes a **configuration error** that should fail fast rather than silently falling back to a default. Choosing between `default` and `mandatory`/`assert` depends on whether the value is truly optional or required.

## 11. Complete Lab: Normalizing Service Configuration on `localhost`

This lab uses string inputs to simulate external API or configuration data. It **does not connect** to other hosts and **does not modify** files or services; tasks only validate and display values. You need a Linux/macOS control node with an Ansible version supporting these filters.

Create `filters-lab.yml`:

```yaml
---
- name: Practice Jinja2 filters and data type checks
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    raw_port: "8080"
    raw_enabled: "false"
    raw_backends: "web01, web02, web03"

    raw_api_json: |
      {"retries": 3, "owner": "platform", "secure": true}

    service_info:
      name: " Inventory API "
      environment: "Production"

  tasks:
    - name: Validate inputs before casting
      ansible.builtin.assert:
        that:
          - raw_port is string
          - raw_port is match('^[0-9]+$')
          - (raw_port | int) >= 1024
          - (raw_port | int) <= 65535
          - raw_enabled is string
          - (raw_enabled | lower) in ['true', 'false']
          - (raw_backends | trim | length) > 0
        fail_msg: "Input configuration does not satisfy the data contract"

    - name: Convert inputs into usable types
      ansible.builtin.set_fact:
        port_number: "{{ raw_port | int }}"
        is_enabled: "{{ raw_enabled | bool }}"
        backend_hosts: "{{ raw_backends | split(',') | map('trim') | list }}"
        api_options: "{{ raw_api_json | from_json }}"
        service_id: "{{ service_info.name | trim | lower | replace(' ', '-') }}"

    - name: Verify converted types and values
      ansible.builtin.assert:
        that:
          - port_number is number
          - port_number == 8080
          - is_enabled is boolean
          - not is_enabled
          - backend_hosts is sequence
          - backend_hosts is not string
          - backend_hosts | length == 3
          - backend_hosts[0] == 'web01'
          - api_options is mapping
          - api_options.retries == 3
          - api_options.secure is boolean
          - service_id == 'inventory-api'

    - name: Display converted values
      ansible.builtin.debug:
        msg:
          - "port={{ port_number }} ({{ port_number | type_debug }})"
          - "enabled={{ is_enabled }} ({{ is_enabled | type_debug }})"
          - "backends={{ backend_hosts | join(';') }}"
          - "retries={{ api_options.retries }}"
          - "service_id={{ service_id }}"

    - name: Format JSON report for display only
      ansible.builtin.debug:
        msg: >-
          {{ {'port': port_number,
              'enabled': is_enabled,
              'backends': backend_hosts,
              'service': service_id}
             | to_nice_json(indent=2, ensure_ascii=False) }}
```

### 11.1. Pre-Execution Checks

```bash
ansible --version

ansible-playbook -i 'localhost,' filters-lab.yml --syntax-check
ansible-playbook -i 'localhost,' filters-lab.yml --list-hosts
ansible-playbook -i 'localhost,' filters-lab.yml --list-tasks
```

`--syntax-check`, `--list-hosts`, and `--list-tasks` only verify syntax and execution scope; they **do not run assertions or evaluate all runtime data**. Next, run:

```bash
ansible-playbook -i 'localhost,' filters-lab.yml
```

Expected: both `assert` tasks succeed and `debug` displays port `8080`, `enabled=False`, three backends, `retries=3`, and `service_id=inventory-api`. Output may vary in how Ansible formats boolean casing or type wrappers; what matters is **correct values and types in `assert`**.

### 11.2. Deliberately Testing Invalid Data

Change `raw_port: "8080"` to `raw_port: "eight-thousand"` and re-run the playbook. The first `assert` task will **fail** before `int` is ever used to generate real configuration.

Restore a valid port, then test `raw_enabled: "flase"`. Checking against `['true', 'false']` catches the typo. This demonstrates the benefit of **validate → convert → use**: reject malformed data at the input boundary instead of converting it into something that looks valid.

### 11.3. When Writing Configuration Templates

In practice, `ansible.builtin.template` can render a `.j2` file from the validated values. Sample `service.conf.j2`:

```jinja2
[service]
name={{ service_id }}
port={{ port_number }}
enabled={{ 'true' if is_enabled else 'false' }}
backends={{ backend_hosts | join(',') }}
```

The `enabled` line here formats the boolean as a **lowercase string** per the illustrative config file's contract. If an application requires `yes/no`, `1/0`, or a JSON boolean, pick the format matching the **application's schema**, rather than assuming Python's `True/False` is always valid.

For JSON configurations, prefer `to_json` on a complete mapping instead of concatenating `{`, quotes, and commas manually. That keeps numeric, boolean, and list types consistent.

## 12. Common Pitfalls When Using Filters

| Symptom | Cause | Fix |
| --- | --- | --- |
| `when: raw_flag` still runs when `raw_flag="false"` | Non-empty string can be truthy | Validate allowed values, then use `raw_flag \| bool` |
| `"abc" \| int` yields an unexpected number | Conversion failed and fell back to default | Validate numeric strings beforehand with `assert`/tests |
| `"a,b" \| list` produces characters | Applied `list` to an unsplit string | Use `split(',')` followed by `list` |
| `map('trim')` does not return a concrete list | `map` may return an iterator | Add `\| list` when materialization is needed |
| `items2dict` raises `KeyError` | Elements lack expected `key/value` fields | Specify `key_name`/`value_name` or fix input data |
| `from_json` fails to parse | Input is invalid JSON or already an object | Check raw string and schema; do not parse objects |
| `from_yaml` receives an already-parsed dictionary | Input is not a string; deprecated behavior | Use `from_yaml` only on YAML strings |
| `default(..., true)` replaces `0` | Second argument replaces all falsy values | Enable only when all falsy values mean missing |
| Output of `to_yaml`/`to_json` used as a mapping | Serialization produces a string | Keep using the original mapping or parse only if truly needed |
| Filter behaves differently after upgrade | Ansible/Jinja2 version changed rules or warnings | Pin core/collections versions, read porting guides, retest |
| Unicode characters become `\u....` in JSON | Default serializer ASCII escaping | Use `ensure_ascii=False` when consumer supports Unicode |
| `debug` leaks secrets after `to_nice_yaml` | Formatting provides no security | Do not print secrets; use Vault, permissions, and `no_log` appropriately |

Additional edge cases to distinguish:

- **Null, empty, and undefined:** `null` is a defined value, `''` is an empty string, and **undefined** means the variable does not exist. `default` treats these states differently.
- **Casting vs. formatting:** `to_json` produces a **JSON string**; `bool` produces a **boolean**; `join` produces a **string** from a list; `dict2items` produces a **list** from a dictionary. Reading the filter name alone is not enough—verify the **output type**.
- **Filters and execution privileges:** filters run on the control node, while rendered parameters may feed into tasks with `become` on target hosts. Correct type conversion does not replace permission and host-scope checks.
- **Template security:** when external data constructs paths, shell commands, or resource names, validate input against a contract and use appropriate modules. `quote` for shell arguments reduces one class of risk, but does not automatically make any shell operation safe in all situations.

## 13. Practice Exercises

### Exercise 1. Port as String

Input `raw_port: "9090"`. Write an expression that adds `10` to the port.

**Answer:** `{{ (raw_port | int) + 10 }}`, producing `9100`. In a real playbook, validate input and port bounds before adding.

### Exercise 2. Misinterpreted Boolean

Input `feature_enabled: "false"`. Why might `when: feature_enabled` still run? What is the right syntax?

**Answer:** `"false"` is a non-empty string and can be evaluated as truthy. After validating it belongs to the supported value set, use `when: feature_enabled | bool`.

### Exercise 3. List from CSV

Input `raw_hosts: "api01, api02, api03"`. Build a trimmed list and join it back with semicolons.

**Answer:**

```jinja2
{{ raw_hosts | split(',') | map('trim') | list }}
{{ raw_hosts | split(',') | map('trim') | join(';') }}
```

The first line returns the list `["api01", "api02", "api03"]`; the second returns the string `api01;api02;api03`.

### Exercise 4. Formatting JSON While Preserving Booleans

Given mapping `{'enabled': false, 'port': 8080}`, produce JSON file content for an API to read.

**Answer:** `{{ {'enabled': false, 'port': 8080} | to_nice_json(indent=2) }}`. Do not manually build `"false"` via string printing if the schema expects a JSON boolean; serializing the mapping preserves proper types.

### Exercise 5. Creating a List to Loop Over a Dictionary

Mapping:

```yaml
services:
  web: 8080
  metrics: 9090
```

**Task:** write a task looping over both services.

**Answer:**

```yaml
- name: Iterate over service names and ports
  ansible.builtin.debug:
    msg: "{{ item.key }}: {{ item.value }}"
  loop: "{{ services | dict2items }}"
```

### Exercise 6. Preventing Data Loss with `default`

A service allows port `0` to request an OS-assigned ephemeral port. Which option preserves `0` when the variable is defined: `service_port | default(8080)` or `service_port | default(8080, true)`?

**Answer:** use `service_port | default(8080)` if you only want fallback when **undefined**. Passing `true` also replaces falsy values like `0` and breaks the configuration's intent.

### Self-Check

- [ ] I know filters evaluate on the control node and do not execute modules on target hosts.
- [ ] I can distinguish filters, tests, and modules, and write `when` with valid syntax.
- [ ] I know `bool` has a valid input set and should not be used indiscriminately on lists/dicts.
- [ ] I can use `type_debug`/type tests to inspect data, and `int`/`float`/`bool` for conversions.
- [ ] I use `split`/`join`/`map` properly when manipulating lists.
- [ ] I understand `dict2items`/`items2dict` and their limitation when keys collide.
- [ ] I understand `to_json`/`to_yaml` produce strings while `from_json`/`from_yaml` parse strings.
- [ ] I validate data before using it in templates, modules, and sensitive outputs.

## 14. Official References

1. [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): type management, `default`, lists/maps, YAML/JSON, formatting, and time.
2. [`ansible.builtin.bool` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/bool_filter.html): supported true/false inputs and warnings on invalid inputs.
3. [`ansible.builtin.type_debug` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html): inspecting data types at render time.
4. [`ansible.builtin.dict2items` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): mapping to list of key–value pairs.
5. [`ansible.builtin.items2dict` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/items2dict_filter.html): list of key–value pairs to mapping.
6. [`ansible.builtin.to_json` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/to_json_filter.html): serialization and the `ensure_ascii` option.
7. [`ansible.builtin.from_yaml` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/from_yaml_filter.html): parsing a YAML **string** into a variable structure.
8. [`ansible.builtin.human_readable` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/human_readable_filter.html): presenting sizes in human-readable form.
9. [`ansible.builtin.strftime` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/strftime_filter.html): formatting timestamps and the UTC option.
10. [Ansible Core 2.18 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.18.html): deprecation warning changes when passing invalid values to `bool` and `from_yaml`.

**Guiding principle:** validate input types and value ranges, convert with the appropriate filter, check the post-conversion result, and only then pass values to modules or templates. When many hosts run the same playbook, a consistent data contract reduces hard-to-spot configuration errors.
